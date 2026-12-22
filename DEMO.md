# Demo (24 seconds)

Video: `demo/taopreflight-demo.mp4` (1280x720, terminal walkthrough).

Script:
1. Problem: subnet launch locks in incentive mechanism; repo risks visible before registration.
2. `python3 -m taopreflight examples/good-subnet` -> 100.0/100 grade A, 35 pass.
3. `python3 -m taopreflight examples/bad-subnet` -> 20.4/100 grade F, committed secret flagged (redacted), no scoring function, no tests.
4. CI gate: `--min-score 70` exits 1 below threshold. Formats Markdown/JSON/SARIF/HTML. GitHub Action and MCP server included.
5. 50 unit tests pass. Calibrated on 8 real subnet repos (BENCHMARK.md).

Reproduce from fresh clone in under 2 minutes, zero dependencies, no wallet/API key/network.
