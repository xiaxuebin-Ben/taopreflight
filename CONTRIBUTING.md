# Contributing

The most useful contribution is a false positive or false negative
with evidence:

1. Run `taopreflight /path/to/repo --format json`.
2. Open an issue with the check ID, the evidence line, and why it is
   wrong. Synthetic snippets only — never paste real keys.
3. If you fix it, add a regression test in `tests/test_audit.py`
   shaped like the real code that triggered it (see the AST tests
   modelled on SN13/SN14/SN15 shapes).

Run before submitting:

```bash
python3 -m unittest discover -s tests -v
python3 -m taopreflight examples/good-subnet --min-score 90
python3 -m taopreflight examples/bad-subnet --min-score 70  # must exit 1
```

Check weights and the catalog (`CHECK_CATALOG` in
`taopreflight/audit.py`) must stay in sync; a test enforces it.
