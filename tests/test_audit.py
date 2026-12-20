import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taopreflight import audit, render_html, render_markdown, render_sarif
from taopreflight.audit import CHECK_CATALOG, diff_reports
from taopreflight.__main__ import main as cli_main
from taopreflight.mcp_server import handle as mcp_handle

ROOT = Path(__file__).resolve().parents[1]


class TestAudit(unittest.TestCase):
    def test_good_example_scores_high(self):
        rep = audit(ROOT / "examples" / "good-subnet")
        self.assertGreaterEqual(rep.score, 90)
        self.assertEqual(rep.grade, "A")

    def test_bad_example_scores_low_and_flags_secret(self):
        rep = audit(ROOT / "examples" / "bad-subnet")
        self.assertLess(rep.score, 40)
        sec = next(c for c in rep.checks if c.id == "SEC-01")
        self.assertEqual(sec.status, "fail")
        self.assertNotIn("sk-live", sec.evidence)  # value redacted

    def test_check_count_and_weights(self):
        rep = audit(ROOT / "examples" / "good-subnet")
        self.assertEqual(len(rep.checks), 35)
        self.assertEqual(sum(c.weight for c in rep.checks), 113)

    def test_every_check_has_evidence_and_fix(self):
        rep = audit(ROOT / "examples" / "bad-subnet")
        for c in rep.checks:
            self.assertTrue(c.evidence, c.id)
            self.assertTrue(c.fix, c.id)

    def test_json_and_sarif_render(self):
        rep = audit(ROOT / "examples" / "bad-subnet")
        d = rep.to_dict()
        self.assertEqual(d["tool"], "taopreflight")
        sarif = json.loads(render_sarif(rep))
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertGreater(len(sarif["runs"][0]["results"]), 0)
        self.assertIn("Score:", render_markdown(rep))

    def test_keyword_stuffing_fails_ast_checks(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "README.md").write_text("scoring timeout anti-gaming sybil validator miner\n")
            (root / "v.py").write_text(
                "class Validator:\n"
                "    def run(self):\n"
                "        self.subtensor.set_weights(weights=[0.5, 0.5])\n")
            rep = audit(root)
            by_id = {c.id: c for c in rep.checks}
            self.assertEqual(by_id["AST-01"].status, "fail")
            self.assertEqual(by_id["AST-02"].status, "fail")
            self.assertEqual(by_id["AST-03"].status, "fail")

    def _audit_snippet(self, files):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "README.md").write_text("# x\n")
            for name, code in files.items():
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(code)
            return {c.id: c for c in audit(root).checks}

    def test_ast_tuple_unpack_and_wrapper_provenance(self):
        # SN13/SN15 shapes: tuple unpacking + submit wrapper + standings
        by_id = self._audit_snippet({"v.py": (
            "class V:\n"
            "    def tick(self):\n"
            "        built = self._build_from_standings(self.fetch())\n"
            "        uids, weights = built\n"
            "        self._submit_weights(uids, weights)\n"
            "    def _submit_weights(self, uids, weights):\n"
            "        self.subtensor.set_weights(uids=uids, weights=weights)\n")})
        self.assertEqual(by_id["AST-01"].status, "pass")

    def test_ast_attribute_weights_provenance(self):
        # SN3/SN14 shapes: plan.normalized_weights / projection.weights
        by_id = self._audit_snippet({"v.py": (
            "def submit(subtensor, plan):\n"
            "    subtensor.set_weights(uids=list(plan.target_uids),\n"
            "                          weights=list(plan.normalized_weights))\n")})
        self.assertEqual(by_id["AST-01"].status, "pass")

    def test_ast_http_and_asyncio_timeouts(self):
        for code in (
            "import httpx\nc = httpx.AsyncClient(timeout=30)\n",
            "from aiohttp import ClientTimeout\nt = ClientTimeout(total=30)\n",
            "import asyncio\nasync def f():\n    await asyncio.wait_for(g(), timeout=20)\n",
            "import requests\nrequests.get(url, timeout=10)\n",
            "def f(p):\n    p.join(timeout=10)\n",
        ):
            by_id = self._audit_snippet({"v.py": code})
            self.assertEqual(by_id["AST-02"].status, "pass", code)

    def test_ast_timeout_only_in_tests_fails(self):
        by_id = self._audit_snippet({
            "v.py": "import requests\nrequests.get(url)\n",
            "tests/test_v.py": "import requests\nrequests.get(url, timeout=10)\n"})
        self.assertEqual(by_id["AST-02"].status, "fail")

    def test_ast_literal_weights_via_variable_still_fails(self):
        by_id = self._audit_snippet({"v.py": (
            "def f(subtensor):\n"
            "    weights = [0.5, 0.5]\n"
            "    subtensor.set_weights(weights=weights)\n")})
        self.assertEqual(by_id["AST-01"].status, "fail")

    def test_self_audit_no_fixture_secret_false_positive(self):
        rep = audit(ROOT)
        sec = next(c for c in rep.checks if c.id == "SEC-01")
        self.assertEqual(sec.status, "pass")

    def test_html_report_escapes_repo_strings(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "<script>alert(1)"
            root.mkdir()
            (root / "README.md").write_text("# x\n")
            out = render_html(audit(root))
            self.assertNotIn("<script>alert(1)", out)
            self.assertIn("&lt;script&gt;", out)
            self.assertIn("/100", out)

    def test_missing_dir_raises(self):
        with self.assertRaises(NotADirectoryError):
            audit(ROOT / "does-not-exist")

    # --- v1.4: catalog, CLI, MCP, robustness ---------------------------
    def test_catalog_matches_auditor(self):
        rep = audit(ROOT / "examples" / "good-subnet")
        live = [(c.id, c.category, c.title, c.weight) for c in rep.checks]
        self.assertEqual(live, list(CHECK_CATALOG))

    def test_cli_list_checks_and_version_paths(self):
        self.assertEqual(cli_main(["--list-checks"]), 0)

    def test_cli_min_score_gate_exit_codes(self):
        good = str(ROOT / "examples" / "good-subnet")
        bad = str(ROOT / "examples" / "bad-subnet")
        self.assertEqual(cli_main([good, "--min-score", "90", "--format", "json"]), 0)
        self.assertEqual(cli_main([bad, "--min-score", "70", "--format", "json"]), 1)

    def test_cli_missing_path_exit_2(self):
        self.assertEqual(cli_main([str(ROOT / "nope")]), 2)

    def test_cli_out_writes_file(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "r.html"
            code = cli_main([str(ROOT / "examples" / "bad-subnet"),
                             "--format", "html", "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertIn("/100", out.read_text())

    def test_mcp_initialize_and_tools_list(self):
        r = mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(r["result"]["serverInfo"]["name"], "taopreflight")
        r = mcp_handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(r["result"]["tools"][0]["name"], "audit_subnet_repo")

    def test_mcp_audit_call_and_gate(self):
        r = mcp_handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                        "params": {"name": "audit_subnet_repo",
                                   "arguments": {"path": str(ROOT / "examples" / "bad-subnet"),
                                                 "min_score": 70}}})
        self.assertFalse(r["result"]["isError"])
        payload = json.loads(r["result"]["content"][1]["text"])
        self.assertLess(payload["score"], 40)
        self.assertFalse(payload["gate_pass"])
        self.assertNotIn("sk-live", r["result"]["content"][1]["text"])

    def test_mcp_bad_path_is_error_not_crash(self):
        r = mcp_handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                        "params": {"name": "audit_subnet_repo",
                                   "arguments": {"path": "/nonexistent-xyz"}}})
        self.assertTrue(r["result"]["isError"])

    def test_empty_dir_scores_low_not_crash(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            rep = audit(d)
            self.assertLess(rep.score, 40)
            self.assertEqual(len(rep.checks), 35)

    def test_syntax_error_and_binary_files_do_not_crash(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "README.md").write_text("# x miner validator\n")
            (root / "broken.py").write_text("def broken(:\n")
            (root / "blob.py").write_bytes(b"\x00\xff" * 5000)
            rep = audit(root)
            self.assertEqual(len(rep.checks), 35)

    def test_sarif_only_non_pass_and_rule_ids(self):
        rep = audit(ROOT / "examples" / "good-subnet")
        sarif = json.loads(render_sarif(rep))
        self.assertEqual(sarif["runs"][0]["results"], [])

    def test_score_bounds_and_grade_ladder(self):
        for name in ("good-subnet", "bad-subnet"):
            rep = audit(ROOT / "examples" / name)
            self.assertGreaterEqual(rep.score, 0)
            self.assertLessEqual(rep.score, 100)
            self.assertIn(rep.grade, "ABCDF")

    def test_pyproject_declares_console_scripts(self):
        text = (ROOT / "pyproject.toml").read_text()
        self.assertIn('taopreflight = "taopreflight.__main__:main"', text)
        self.assertIn("taopreflight-mcp", text)

    def test_sarif_has_rule_metadata_for_all_checks(self):
        sarif = json.loads(render_sarif(audit(ROOT / "examples" / "bad-subnet")))
        rules = sarif["runs"][0]["tool"]["driver"]["rules"]
        self.assertEqual(len(rules), 35)
        self.assertEqual({r["id"] for r in rules},
                         {c[0] for c in CHECK_CATALOG})

    def test_ignore_downgrades_to_warn_with_reason(self):
        rep = audit(ROOT / "examples" / "bad-subnet", ignore={"SEC-01"})
        sec = next(c for c in rep.checks if c.id == "SEC-01")
        self.assertEqual(sec.status, "warn")
        self.assertIn("ignored via config", sec.evidence)
        self.assertGreater(rep.score, 20.4)

    def test_diff_reports_fixed_and_regressed(self):
        old = audit(ROOT / "examples" / "bad-subnet").to_dict()
        d = diff_reports(old, audit(ROOT / "examples" / "good-subnet"))
        self.assertGreater(d["score_delta"], 70)
        self.assertTrue(d["fixed"])
        self.assertEqual(d["regressed"], [])
        back = diff_reports(audit(ROOT / "examples" / "good-subnet").to_dict(),
                            audit(ROOT / "examples" / "bad-subnet"))
        self.assertTrue(back["regressed"])

    def test_cli_baseline_and_ignore_flags(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "base.json"
            self.assertEqual(cli_main([str(ROOT / "examples" / "bad-subnet"),
                                       "--format", "json", "--out", str(base)]), 0)
            self.assertEqual(cli_main([str(ROOT / "examples" / "good-subnet"),
                                       "--baseline", str(base)]), 0)
            self.assertEqual(cli_main([str(ROOT / "examples" / "bad-subnet"),
                                       "--ignore", "SEC-01,DOC-07",
                                       "--format", "json"]), 0)


if __name__ == "__main__":
    unittest.main()
