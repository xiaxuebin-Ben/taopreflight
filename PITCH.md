# TaoPreflight — pitch

*The repo auditor. It reads your subnet code before you pay to
register — not a live-chain monitor.*

## Problem
Registering a Bittensor subnet costs real TAO and locks in an incentive
mechanism. The failures that kill launches early are usually visible in
the repo first: no scoring function feeding set_weights, no anti-gaming
story, committed keys, hardcoded weights, no tests, no testnet path.
Reviewers find them by hand, late, or miners find them after spending
registration and hardware money.

## Product
One offline command audits a subnet repo with 35 weighted checks in
6 categories. Every finding cites file:line evidence and a concrete
fix. Three AST checks verify structure, not keywords: scoring actually
feeds set_weights, a timeout actually bounds miner work, no literal
weight vector. Output: Markdown, JSON, SARIF, HTML. CI gate via
--min-score and a GitHub Action. MCP server for coding agents.
Zero dependencies, no wallet, no API key. The audit runs offline —
safe on a private repo before launch; the only network command is an
explicit read-only `probe`. On PyPI as `taopreflight` v1.7.0.

## Not the same "preflight" (read this before merging us)
There is another hackathon entry with a similar name: Subnet Preflight
(pedieth/subnet-preflight). It simulates incentive outcomes from live
chain data and monitors running subnets — dashboard, endpoint probes,
epoch snapshots. Good tool, later stage. It needs a subnet, or at
least a scenario, to exist.

TaoPreflight works one step earlier and on a different input: your
repo's code, before registration. It answers "does this validator
actually compute weights from scores, or is that only in the README?"
by tracing the AST data flow into `set_weights`. No chain, no
scenario file; the audit runs offline, and the one network command is
an explicit read-only `probe` (endpoint liveness + epoch fingerprint,
no wallet, no transaction). After launch it also gates the weight
vector each epoch, previews repairs with `--simulate`, and applies
them with `--fix`. Live monitoring tells you what your subnet did.
TaoPreflight tells you whether the code you are about to pay to
register can do what it claims.

|  | TaoPreflight | Subnet Preflight (live-chain layer) |
|---|---|---|
| Input | repo code | live chain data / scenario file |
| When | before registration | after the subnet exists |
| Core check | AST provenance: scoring output reaches `set_weights` | incentive simulation vs on-chain outcomes |
| Network | audit offline; optional read-only probe | live endpoint required |

## Evidence it works
- Bundled examples: clean subnet 100.0/A (35/35), broken subnet
  20.4/F with the committed secret flagged and redacted.
- Calibrated on 8 real public subnet repos at pinned commits:
  mean 89.1, median 92.9. Hand-read false positives were fixed and
  documented in BENCHMARK.md, including the limits.
- 56 unit tests, all passing (2026-12-24), CI green,
  keyword-stuffing test proves docs alone cannot pass the AST checks.
- Every number above is checkable in minutes: pinned-commit benchmark
  table, test suite in the repo, v1.7.0 installable from PyPI. For
  comparison, Subnet Preflight's headline figures (135 subnets scored,
  simulator matched on 103, as of 2026-12-16) are self-reported in its
  README with a block number; we have not independently recomputed
  them, and we don't claim they're wrong — they're just a different
  kind of evidence from a different layer. Ours you can re-run.
- Runtime gate too: `taopreflight weights` checks the actual vector
  before set_weights (duplicate UIDs, NaN/negative weights, one miner
  taking most emissions, epoch-over-epoch churn), `--simulate`
  previews the repair, `--fix` writes the repaired vector — repo
  audit before launch, weight gate every epoch after.

## Who pays, eventually
The checker stays free and MIT — it is a trust tool. Paid surfaces to
test after the hackathon: hosted preflight reports for launch teams
(private-repo audit + reviewer-ready PDF), CI/badge service for subnet
repos, and launch-review consulting using the report as the checklist.
No adoption claims yet; the next step is pilot reports for 3 subnet
teams and repeat use by 2 of them within 30 days.

## Why now
Subnet launches keep coming, agent-written subnet code is rising, and
agents need machine-readable gates. SARIF + JSON + MCP make
TaoPreflight usable by humans in CI and by agents before they submit
a registration transaction.
