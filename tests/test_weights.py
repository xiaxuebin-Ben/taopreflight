import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taopreflight import check_weights, render_weights_markdown
from taopreflight.__main__ import main as cli_main

ROOT = Path(__file__).resolve().parents[1]
GOOD = {"uids": [3, 7, 12, 21, 34], "weights": [0.28, 0.24, 0.2, 0.16, 0.12]}
PREV = {"uids": [3, 7, 12, 21, 34], "weights": [0.26, 0.25, 0.21, 0.16, 0.12]}


def by_id(rep):
    return {c.id: c for c in rep.checks}


class TestWeights(unittest.TestCase):
    def test_good_vector_passes_with_prev(self):
        rep = check_weights(GOOD, PREV)
        self.assertTrue(rep.ok)
        self.assertTrue(all(c.status == "pass" for c in rep.checks))
        self.assertAlmostEqual(rep.churn, 0.02, places=6)
        self.assertEqual(rep.top_uid, 3)

    def test_all_three_shapes_parse(self):
        shapes = [
            GOOD,
            [{"uid": u, "weight": w} for u, w in zip(GOOD["uids"], GOOD["weights"])],
            {str(u): w for u, w in zip(GOOD["uids"], GOOD["weights"])},
            {"weights": {str(u): w for u, w in zip(GOOD["uids"], GOOD["weights"])}},
        ]
        for shape in shapes:
            rep = check_weights(shape, PREV)
            self.assertTrue(rep.ok, shape)
            self.assertEqual(rep.entries, 5)

    def test_duplicate_uid_fails(self):
        rep = check_weights({"uids": [3, 3, 7], "weights": [0.4, 0.3, 0.3]}, PREV)
        self.assertEqual(by_id(rep)["WGT-01"].status, "fail")
        self.assertIn("duplicate UID(s): 3", by_id(rep)["WGT-01"].evidence)
        self.assertFalse(rep.ok)

    def test_nan_negative_and_string_weights_fail(self):
        rep = check_weights(
            [{"uid": 1, "weight": float("nan")},
             {"uid": 2, "weight": -0.5},
             {"uid": 3, "weight": "high"},
             {"uid": 4, "weight": float("inf")}], PREV)
        ev = by_id(rep)["WGT-02"].evidence
        self.assertEqual(by_id(rep)["WGT-02"].status, "fail")
        for needle in ("UID 1: NaN", "UID 2: negative", "UID 3: non-numeric",
                       "UID 4: infinite"):
            self.assertIn(needle, ev)

    def test_empty_and_zero_vectors_fail(self):
        for data in ({"uids": [], "weights": []},
                     {"uids": [1, 2], "weights": [0.0, 0.0]}):
            rep = check_weights(data, PREV)
            self.assertEqual(by_id(rep)["WGT-03"].status, "fail")
            self.assertFalse(rep.ok)

    def test_unnormalised_total_warns_not_fails(self):
        rep = check_weights({"uids": [1, 2, 3], "weights": [2.0, 1.5, 1.5]},
                            {"uids": [1, 2, 3], "weights": [0.4, 0.3, 0.3]})
        self.assertEqual(by_id(rep)["WGT-03"].status, "warn")
        self.assertTrue(rep.ok)

    def test_concentration_fail_and_warn_bands(self):
        rep = check_weights({"uids": [1, 2], "weights": [0.8, 0.2]}, PREV)
        self.assertEqual(by_id(rep)["WGT-04"].status, "fail")
        self.assertIn("80.0%", by_id(rep)["WGT-04"].evidence)
        rep = check_weights({"uids": [1, 2, 3], "weights": [0.4, 0.35, 0.25]}, PREV)
        self.assertEqual(by_id(rep)["WGT-04"].status, "warn")
        # operator can raise the cap for a legitimately concentrated subnet
        rep = check_weights({"uids": [1, 2], "weights": [0.8, 0.2]}, PREV,
                            max_share=0.9)
        self.assertNotEqual(by_id(rep)["WGT-04"].status, "fail")

    def test_churn_spike_fails_and_names_swing(self):
        prev = {"uids": [1, 2, 3], "weights": [0.34, 0.33, 0.33]}
        now = {"uids": [1, 4, 5], "weights": [0.34, 0.33, 0.33]}
        rep = check_weights(now, prev)
        self.assertEqual(by_id(rep)["WGT-05"].status, "fail")
        self.assertIn("2 UID(s) entered, 2 dropped", by_id(rep)["WGT-05"].evidence)
        self.assertGreater(rep.churn, 0.5)

    def test_no_prev_warns_churn_unmeasured(self):
        rep = check_weights(GOOD)
        self.assertEqual(by_id(rep)["WGT-05"].status, "warn")
        self.assertIsNone(rep.churn)
        self.assertTrue(rep.ok)

    def test_shape_errors_raise_value_error(self):
        for bad in ({"uids": [1], "weights": [0.5, 0.5]},
                    [{"uid": 1}], 42, "nope"):
            with self.assertRaises(ValueError):
                check_weights(bad)

    def test_report_dict_and_markdown(self):
        rep = check_weights(GOOD, PREV, target="epoch-42.json")
        d = rep.to_dict()
        self.assertEqual(d["mode"], "weights")
        self.assertTrue(d["ok"])
        self.assertEqual(len(d["checks"]), 5)
        md = render_weights_markdown(rep)
        self.assertIn("OK to submit", md)
        self.assertIn("WGT-04", md)
        bad = render_weights_markdown(check_weights({"uids": [1], "weights": [1.0]}))
        self.assertIn("DO NOT SUBMIT", bad)

    def test_cli_weights_exit_codes(self):
        good = str(ROOT / "examples" / "weights-good.json")
        prev = str(ROOT / "examples" / "weights-prev.json")
        bad = str(ROOT / "examples" / "weights-bad.json")
        self.assertEqual(cli_main(["weights", good, "--prev", prev]), 0)
        self.assertEqual(cli_main(["weights", good, "--prev", prev,
                                   "--format", "json"]), 0)
        self.assertEqual(cli_main(["weights", bad]), 1)          # dup/NaN/negative
        self.assertEqual(cli_main(["weights", good, "--strict"]), 1)  # no prev = warn
        self.assertEqual(cli_main(["weights", str(ROOT / "nope.json")]), 2)

    def test_cli_weights_bad_json_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "w.json"
            p.write_text("{not json")
            self.assertEqual(cli_main(["weights", str(p)]), 2)
            p.write_text(json.dumps({"uids": [1, 2], "weights": [0.9, 0.1]}))
            self.assertEqual(cli_main(["weights", str(p),
                                       "--max-share", "0.95"]), 0)


if __name__ == "__main__":
    unittest.main()


class TestFixAndSimulate(unittest.TestCase):
    def test_fix_merges_drops_and_normalises(self):
        from taopreflight import fix_weights
        fix = fix_weights([{"uid": 3, "weight": 0.3}, {"uid": 3, "weight": 0.1},
                           {"uid": 7, "weight": -0.2},
                           {"uid": 9, "weight": float("nan")},
                           {"uid": 12, "weight": float("inf")},
                           {"uid": "x", "weight": 0.5},
                           {"uid": 21, "weight": 0.6}])
        self.assertEqual(fix.vector["uids"], [3, 21])
        self.assertAlmostEqual(sum(fix.vector["weights"]), 1.0, places=6)
        joined = " ".join(fix.changes)
        for needle in ("merged 2 entries for UID 3", "negative", "NaN",
                       "infinite", "invalid UID"):
            self.assertIn(needle, joined)

    def test_fix_caps_and_redistributes_proportionally(self):
        from taopreflight import check_weights, fix_weights
        fix = fix_weights({"uids": [1, 2, 3], "weights": [0.8, 0.15, 0.05]})
        self.assertEqual(fix.vector["weights"], [0.5, 0.375, 0.125])
        self.assertEqual(fix.capped, [1])
        self.assertTrue(check_weights(fix.vector, {"uids": [1, 2, 3], "weights": [0.4, 0.35, 0.25]}).ok)

    def test_fix_cap_cascades_to_second_miner(self):
        from taopreflight import fix_weights
        # capping UID 1 pushes UID 2 over a tight cap; water-filling must
        # cap it too and still sum to 1
        fix = fix_weights({"uids": [1, 2, 3, 4],
                           "weights": [0.7, 0.2, 0.05, 0.05]},
                          max_share=0.3)
        self.assertTrue(all(w <= 0.3 + 1e-9 for w in fix.vector["weights"]))
        self.assertAlmostEqual(sum(fix.vector["weights"]), 1.0, places=6)
        self.assertEqual(sorted(fix.capped), [1, 2])

    def test_fix_unreachable_cap_and_unsalvageable(self):
        from taopreflight import fix_weights
        fix = fix_weights({"uids": [3], "weights": [2.0]})
        self.assertEqual(fix.vector["weights"], [1.0])
        self.assertIn("unreachable", " ".join(fix.changes))
        for bad in ({"uids": [1, 2], "weights": [0.0, -1.0]},
                    [{"uid": 1, "weight": float("nan")}]):
            with self.assertRaises(ValueError):
                fix_weights(bad)

    def test_simulate_before_after_metrics(self):
        from taopreflight import render_fix_markdown, simulate_weights
        sim = simulate_weights({"uids": [1, 2, 3], "weights": [0.8, 0.15, 0.05]},
                               {"uids": [1, 2, 3], "weights": [0.4, 0.35, 0.25]})
        self.assertFalse(sim["before"].ok)
        self.assertTrue(sim["after"].ok)
        self.assertGreater(sim["after"].effective_miners,
                           sim["before"].effective_miners)
        self.assertLess(sim["after"].churn, sim["before"].churn)
        md = render_fix_markdown(sim, simulated=True)
        self.assertIn("dry run, nothing written", md)
        self.assertIn("80.0%", md)
        self.assertIn("50.0%", md)

    def test_cli_fix_simulate_and_fix_out(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "w.json"
            src.write_text(json.dumps(
                {"uids": [1, 1, 2, 3], "weights": [0.6, 0.2, 0.15, 0.05]}))
            prev = Path(d) / "prev.json"
            prev.write_text(json.dumps(
                {"uids": [1, 2, 3], "weights": [0.4, 0.35, 0.25]}))
            self.assertEqual(cli_main(["weights", str(src), "--simulate",
                                       "--prev", str(prev)]), 0)
            self.assertEqual(cli_main(["weights", str(src), "--simulate",
                                       "--format", "json"]), 0)
            out = Path(d) / "fixed.json"
            self.assertEqual(cli_main(["weights", str(src), "--fix",
                                       "--fix-out", str(out)]), 0)
            fixed = json.loads(out.read_text())
            self.assertEqual(fixed["uids"], [1, 2, 3])
            self.assertAlmostEqual(sum(fixed["weights"]), 1.0, places=6)
            # unsalvageable input exits 2, never writes a fake fix
            src.write_text(json.dumps({"uids": [1], "weights": [0.0]}))
            self.assertEqual(cli_main(["weights", str(src), "--fix"]), 2)
