# Changelog
## 1.6.0 — 2026-12-21
- Runtime weight-vector gate: `taopreflight weights <file.json> [--prev <file.json>]` checks the vector about to reach set_weights — WGT-01 duplicate/invalid UIDs, WGT-02 NaN/infinite/negative/non-numeric weights named by UID, WGT-03 empty/unnormalised vector, WGT-04 single-miner concentration (top share + effective miners, `--max-share`), WGT-05 churn vs previous epoch (emissions moved, entered/dropped UIDs, largest swing, `--max-churn`). Accepts {uids,weights} / [{uid,weight}] / {uid:weight}; exit 1 on fail (warnings too with `--strict`), 2 on invalid input; `check_weights` library API; example vectors in examples/. Tests 31 -> 44.
## 1.5.0 — 2026-12-20
- SARIF driver rule metadata for all 35 checks (GitHub code scanning ready). Baseline diff (`--baseline report.json`: score delta, fixed/regressed). Check ignore via `--ignore` or `taopreflight.toml`, downgraded to warn with reason recorded, never silently dropped. Live sample page `docs/index.html`, cover image, reproducible `scripts/benchmark.py`, Action branding. Tests 27 -> 31.
## 1.4.0 — 2026-12-20
- Installable package (pyproject, `taopreflight` + `taopreflight-mcp` console scripts, still zero dependencies). MCP stdio server with one read-only `audit_subnet_repo` tool for coding agents. CLI `--version` and `--list-checks` (35-check catalog, test-synced). README rewritten (badges, correct clone/install, sample output); PITCH.md, SECURITY.md, expanded CONTRIBUTING.md; sample HTML reports in docs/. Tests 14 -> 27 (CLI exit codes, MCP protocol, empty/binary/syntax-error robustness).
## 1.3.0 — 2026-12-19
- AST false-positive calibration from the real-repo benchmark (BENCHMARK.md): AST-01 provenance now follows tuple unpacking, attribute weights (plan.normalized_weights), weight-building calls (normalize/process_weights/standings), and submit wrappers (_submit_weights, chain.set_weights); bare req.weights API passthrough does not count. AST-02 accepts timeouts on HTTP client/verbs, ClientTimeout/Timeout objects, asyncio.wait_for, process/thread join/wait, socket settimeout; test/.github/scripts files excluded from AST evidence. AST-03 ignores single-UID burn literals. Benchmark mean 85.0 -> 89.1 on the same 8 snapshots; AST-01 fails 7/8 -> 3/8, AST-02 7/8 -> 1/8. 14 tests; good example 100.0, bad 20.4 unchanged.
## 1.2.0 — 2026-12-18
- V3 slice pulled forward: self-contained HTML report (`--format html`, all repo strings escaped, no scripts/external assets) and composite GitHub Action (`action.yml`: score output, step summary, min-score gate). 9 tests.
## 1.1.0 — 2026-12-18
- V2 slice: 3 AST structural checks (35 total), fixture/pattern false-positive fixes, keyword-stuffing test.
## 1.0.0 — 2026-12-16
- V1: 32 checks, MD/JSON/SARIF, CI gate, examples, tests.
