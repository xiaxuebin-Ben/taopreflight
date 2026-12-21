# TaoPreflight — pitch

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
Zero dependencies, no wallet, no API key, no network — safe to run on
a private repo before launch.

## Evidence it works
- Bundled examples: clean subnet 100.0/A (35/35), broken subnet
  20.4/F with the committed secret flagged and redacted.
- Calibrated on 8 real public subnet repos at pinned commits:
  mean 89.1, median 92.9. Hand-read false positives were fixed and
  documented in BENCHMARK.md, including the limits.
- 44 unit tests, CI green, keyword-stuffing test proves docs alone
  cannot pass the AST checks.
- Runtime gate too: `taopreflight weights` checks the actual vector
  before set_weights (duplicate UIDs, NaN/negative weights, one miner
  taking most emissions, epoch-over-epoch churn) — repo audit before
  launch, weight gate every epoch after.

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
