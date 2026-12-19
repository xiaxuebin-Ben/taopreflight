import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taopreflight import audit, render_html, render_markdown, render_sarif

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


if __name__ == "__main__":
    unittest.main()
