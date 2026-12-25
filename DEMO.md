# Demo

## v2 (78 seconds, current)

Video: `demo/taopreflight-demo-v2.mp4` (1280x720, terminal walkthrough
with burned-in captions, no voiceover).

Script:
1. Hook: "Before you pay to register a subnet, audit the repo."
   Live monitors watch a running subnet; TaoPreflight reads the code
   before launch. 35 weighted checks, evidence file:line, no keys,
   no network, zero dependencies.
2. Real run on leadpoet/leadpoet (audited 2026-12-25):
   `pip install taopreflight && taopreflight .` -> 85.4/100 grade A,
   3984 files scanned, 29 pass / 3 warn / 3 fail. AST-01 fail:
   no `set_weights` call in parsed Python, only mentions in tests
   (`tests/test_repo_boundaries.py:21`,
   `tests/test_arena_validator_restart.py:69`). SEC-01 and DOC-02
   fails shown with evidence.
3. Evidence: `python3 scripts/benchmark.py` reproduces the 8-repo
   benchmark (snapshots 2026-12-18, mean 89.1, median 92.9) and the
   per-check fail rates (AST-01/DOC-02/INC-01 3/8 = 37.5%,
   22 of 35 checks 0/8). Small-n caveat stated on screen.
4. Honesty: false-positive ledger (SEC-01 test-wallet fixture likely
   false positive; AST false fails 7/8 in 1.2.0 fixed in 1.3.0).
   No full-sample false-positive rate claimed. Not a security audit,
   not financial advice, does not rate incentive quality.
5. CI gate: `taopreflight . --min-score 70` on examples/bad-subnet
   (20.4/100 grade F) exits 1 and blocks the merge.
   Close: `pip install taopreflight`, v1.8.0 on PyPI, 58 tests, MIT.

## v1 (24 seconds, superseded)

Video: `demo/taopreflight-demo.mp4` (1280x720, terminal walkthrough).

Script:
1. Problem: subnet launch locks in incentive mechanism; repo risks visible before registration.
2. `python3 -m taopreflight examples/good-subnet` -> 100.0/100 grade A, 35 pass.
3. `python3 -m taopreflight examples/bad-subnet` -> 20.4/100 grade F, committed secret flagged (redacted), no scoring function, no tests.
4. CI gate: `--min-score 70` exits 1 below threshold. Formats Markdown/JSON/SARIF/HTML. GitHub Action and MCP server included.
5. 50 unit tests pass. Calibrated on 8 real subnet repos (BENCHMARK.md).

Reproduce from fresh clone in under 2 minutes, zero dependencies, no wallet/API key/network.
