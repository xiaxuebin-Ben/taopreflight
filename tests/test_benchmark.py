import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location(
    "benchmark", Path(__file__).parents[1] / "scripts" / "benchmark.py")
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


def rep(*checks):
    return SimpleNamespace(checks=[
        SimpleNamespace(id=i, title=t, status=s) for i, t, s in checks])


class PerCheckRates(unittest.TestCase):
    def test_counts_fail_warn_pass(self):
        rows = bench.per_check_rates([
            rep(("AST-01", "feeds", "fail"), ("DOC-01", "readme", "pass")),
            rep(("AST-01", "feeds", "warn"), ("DOC-01", "readme", "pass")),
            rep(("AST-01", "feeds", "pass"), ("DOC-01", "readme", "fail")),
        ])
        self.assertEqual(rows, [("AST-01", "feeds", 1, 1, 3),
                                ("DOC-01", "readme", 1, 0, 3)])

    def test_missing_check_not_counted(self):
        rows = bench.per_check_rates([rep(("AST-01", "feeds", "fail")),
                                      rep()])
        self.assertEqual(rows, [("AST-01", "feeds", 1, 0, 1)])


if __name__ == "__main__":
    unittest.main()
