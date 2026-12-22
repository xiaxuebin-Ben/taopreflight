# TaoPreflight

[![ci](https://github.com/xiaxuebin-Ben/taopreflight/actions/workflows/ci.yml/badge.svg)](https://github.com/xiaxuebin-Ben/taopreflight/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![zero dependencies](https://img.shields.io/badge/dependencies-0-green)
![MIT](https://img.shields.io/badge/license-MIT-green)

**35-check Bittensor subnet launch auditor. Evidence-linked score, SARIF
output, CI gate, MCP server. Zero dependencies, no wallet, no API key,
no network.**

A subnet launch locks in an incentive mechanism and asks miners to spend
registration TAO and hardware. Most launch failures are visible in the
repo before launch: no scoring function, no anti-gaming story, committed
keys, no tests, no testnet instructions, hardcoded weights. Existing
tools monitor live subnets or simulate mechanisms. TaoPreflight audits
the repository you are about to launch, **before you pay to register**.
It audits repos that ship a miner and a validator, and checks the
validator's scoring path in code, not just in prose.

- **Demo video (24s):** [`demo/taopreflight-demo.mp4`](demo/taopreflight-demo.mp4) — script in [DEMO.md](DEMO.md)
- **Live sample reports:** [`docs/index.html`](docs/index.html) (enable GitHub Pages on `docs/` for a public URL)
- **Sample reports:** [`docs/sample-good.html`](docs/sample-good.html) (100.0/A) · [`docs/sample-bad.html`](docs/sample-bad.html) (20.4/F)
- **Real-repo benchmark:** 8 public subnet repos, mean 89.1 — [BENCHMARK.md](BENCHMARK.md)
- **Pitch / go-to-market:** [PITCH.md](PITCH.md)

## Quickstart

```bash
git clone https://github.com/xiaxuebin-Ben/taopreflight.git
cd taopreflight
python3 -m taopreflight examples/good-subnet   # 100.0/100 grade A, 35/35 pass
python3 -m taopreflight examples/bad-subnet    # 20.4/100 grade F, secret flagged (redacted)
python3 -m taopreflight /path/to/your-subnet --min-score 70   # CI gate, exit 1 below 70
```

Or install it (still zero dependencies, Python 3.10+ stdlib only):

```bash
pip install git+https://github.com/xiaxuebin-Ben/taopreflight.git
taopreflight /path/to/your-subnet --format html --out report.html
taopreflight --list-checks     # all 35 checks, categories, weights
taopreflight --version
```

## What the output looks like

```text
# TaoPreflight report — examples/bad-subnet

Score: 20.4/100 (grade F) · 2 files scanned · 3 pass / 9 warn / 23 fail

- [FAIL] AST-01 Scoring output actually feeds set_weights (AST) (0.0/4)
  evidence: no set_weights call in parsed Python
  fix: Compute weights from measured scores in code, not only in docs.
- [FAIL] SEC-01 No committed secrets / keys (0.0/6)
  evidence: miner/miner.py:1 (hardcoded-api-key, value redacted)
  fix: Remove secrets, rotate them, load from environment only.
```

Every finding cites `file:line` evidence or states exactly what is
missing, plus a concrete fix. Formats: Markdown, JSON, SARIF (GitHub
code scanning), self-contained HTML.

## The 35 checks

6 categories, 113 points: Documentation & onboarding (22), Subnet
structure (21), Incentive & gaming safety (31), Security & keys (15),
Reliability & operations (14), Developer experience (10).
`taopreflight --list-checks` prints the full catalog.

Three checks are **AST-structural**, not keyword matching — a README
saying "timeout" or "scoring" earns nothing:

- **AST-01** scoring output actually feeds `set_weights`, tracking
  provenance through tuple unpacking, attribute weights
  (`plan.normalized_weights`), weight-building calls, and submit
  wrappers (`_submit_weights`, `chain.set_weights`). A bare
  `req.weights` API passthrough does not count.
- **AST-02** a timeout actually bounds miner/HTTP work: `timeout=` on
  query/HTTP/async/process calls, `ClientTimeout` objects, socket
  `settimeout`. Timeouts that only exist in tests do not count.
- **AST-03** no literal weight vector reaches `set_weights`
  (single-UID burn scripts excluded — that literal is the mechanism).

## Calibrated on real subnet repos

8 real public subnet repositories audited at pinned commits
(2026-12-18 snapshots, re-audited after AST false-positive fixes):
mean **89.1**, median 92.9, range 68.1–98.2, six of eight grade A.
False positives found by hand-reading the flagged source were fixed,
not hidden — full table, failure patterns, and limits in
[BENCHMARK.md](BENCHMARK.md). It is a calibration exercise for the
tool, not a quality ranking of the subnets.

## Use it in CI (GitHub Action)

```yaml
- uses: actions/checkout@v4
- uses: xiaxuebin-Ben/taopreflight@main
  with:
    min-score: "70"
```

The composite action (`action.yml`) outputs the score, writes the
report to the step summary, and fails the job below `min-score`.
SARIF output feeds GitHub code scanning:
`taopreflight . --format sarif --out taopreflight.sarif`.

## Use it from a coding agent (MCP)

Zero-dependency MCP server over stdio, one read-only tool
`audit_subnet_repo(path, min_score?)`:

```bash
python3 -m taopreflight.mcp_server     # or: taopreflight-mcp after pip install
```

```json
{"mcpServers": {"taopreflight": {"command": "taopreflight-mcp"}}}
```

Agents can preflight a subnet repo before registration and get the
structured JSON report back, secret values redacted.

## Runtime weight-vector gate

The repo audit checks scoring code exists. The `weights` subcommand
checks the vector that code produced, right before `set_weights`:

```bash
taopreflight weights epoch-42.json --prev epoch-41.json   # exit 1 = do not submit
taopreflight weights examples/weights-bad.json            # duplicate UID, NaN, negative
```

Five checks (WGT-01…05), same evidence-plus-fix style: duplicate or
invalid UIDs, NaN/infinite/negative/non-numeric weights (named by UID),
empty or unnormalised vector, single-miner concentration (top share +
effective-miner count, `--max-share` to tune), and churn vs the
previous epoch (`--prev`: share of emissions moved, UIDs entered/
dropped, largest swing; `--max-churn` to tune). Accepts
`{uids, weights}`, `[{uid, weight}]`, or `{uid: weight}` JSON.
`--strict` also fails on warnings; invalid input exits 2. Library use:
`from taopreflight import check_weights`.

It can also repair the vector, not only report on it:

```bash
taopreflight weights epoch-42.json --simulate --prev epoch-41.json  # dry run, writes nothing
taopreflight weights epoch-42.json --fix --fix-out epoch-42-fixed.json
```

`--simulate` previews the repair: before/after verdict, top share,
effective miners and churn, plus every change it would make.
`--fix` applies it — duplicate UIDs merged (summed), invalid UIDs and
NaN/infinite/negative/non-numeric weights dropped, total normalised
to 1, and any miner above `--max-share` capped with the excess
redistributed to the rest in proportion to their shares (repeated
until nobody is over the cap). The fixed JSON goes to stdout, or to
`--fix-out FILE`. An all-zero/unsalvageable vector exits 2 instead of
inventing weights; a cap that is mathematically unreachable (e.g. one
miner, 50% cap) is flagged for manual review, never faked. Exit code
reflects the repaired vector. Library use:
`from taopreflight import fix_weights, simulate_weights`.

## Baseline diff and config

```bash
taopreflight . --format json --out baseline.json   # save before a refactor
taopreflight . --baseline baseline.json            # score delta, fixed, regressed
taopreflight . --ignore SEC-01                     # downgrade a check to warn, reason recorded
```

Or commit a `taopreflight.toml` in the audited repo:

```toml
[tool.taopreflight]
ignore = ["SEC-01"]   # e.g. deterministic test-wallet fixtures; reason stays in the report
```

Ignored checks are never silently dropped: they become warnings with
the original evidence preserved.

## What it does not do

It does **not** rate whether an incentive mechanism is good — that
needs simulation and live data, and other tools do it well. It is a
static launch-readiness audit: not a security audit, not financial
advice. It flags launch risks a human reviewer can verify in minutes.

## Development

```bash
python3 -m unittest discover -s tests -v   # 50 tests
python3 -m taopreflight examples/good-subnet --min-score 90
```

## Hackathon disclosure

Built from scratch for the 2026 Bittensor Global Hackathon (HackQuest),
Track 2: Developer Tools & Infrastructure, starting 2026-12-16.
No pre-existing code. MIT licensed.
