# TaoPreflight v1.3 — 35-check Bittensor subnet launch auditor, evidence-linked score, SARIF + CI gate, $0 no-key

**Problem.** A subnet launch locks in an incentive mechanism and asks miners
to spend registration TAO and hardware. Most launch failures a reviewer can
see in the repo before launch: no scoring function, no anti-gaming story,
committed keys, no tests, no testnet instructions, hardcoded weights.
Existing tools monitor live subnets or simulate mechanisms. TaoPreflight
audits the repository you are about to launch, before you pay to register.

**What it does.** One command scans a subnet repo with 35 weighted checks in
6 categories (docs, structure, incentive/gaming safety, security/keys,
reliability, developer experience). Every finding cites `file:line` evidence
or states exactly what is missing, plus a concrete fix. Output: Markdown,
JSON, SARIF, or a self-contained HTML report for GitHub code scanning. `--min-score` turns it into a CI gate.

Zero dependencies. No wallet. No API key. No network. Python 3.10+ stdlib only.

## Quickstart / install

```bash
git clone <this-repo> && cd bittensor-hackquest
python3 -m taopreflight examples/good-subnet   # 100.0/100 grade A
python3 -m taopreflight examples/bad-subnet    # 20.4/100 grade F, secret flagged (redacted)
python3 -m taopreflight /path/to/your-subnet --format json
python3 -m taopreflight /path/to/your-subnet --format html --out report.html
python3 -m taopreflight /path/to/your-subnet --min-score 70   # CI gate, exit 1 below 70
python3 -m unittest discover -s tests -v
```

## Miner and validator

TaoPreflight is a developer tool (Track 2), not a subnet. It audits repos
that contain a miner (axon/`forward`) and a validator (`dendrite`,
`set_weights`, scoring). The bundled `examples/good-subnet` shows the
miner/validator layout, testnet NetUID instructions, and incentive
documentation the checks look for.

## Incentive mechanism checks

The auditor verifies, with evidence: an explicit scoring function,
anti-gaming/Sybil/collusion defences, miner-query timeouts, score
normalisation before `set_weights`, no hardcoded weight vector, and a
stated ground-truth/verification method. It does **not** rate whether a
mechanism is good — that needs simulation and live data (other tools do
this well). It flags launch risks a human reviewer can verify in minutes.

## Hackathon disclosure

Built from scratch for the 2026 Bittensor Global Hackathon (HackQuest),
Track 2: Developer Tools & Infrastructure, starting 2026-12-16.
No pre-existing code. MIT licensed. Demo video: `demo/taopreflight-demo.mp4`, script in DEMO.md. Pitch: PLAN.md.

## Roadmap

- V2 (done, 2026-12-19): AST structural checks (scoring feeds set_weights,
  timeout actually passed, no literal weights), calibrated on 8 real subnet
  repos — see BENCHMARK.md. Provenance follows tuple unpacking, attribute
  weights, and submit wrappers; timeouts count on HTTP/async/process calls.
- V3 (started 2026-12-18): GitHub Action (`action.yml`, composite, score
  output + step summary) and self-contained HTML report done; diff mode next.
  Usage in a subnet repo:
  ```yaml
  - uses: actions/checkout@v4
  - uses: <owner>/taopreflight@v1
    with: { min-score: "70" }
  ```
- V4: adversarial self-challenge — gaming-pattern checks from real
  subnet incidents; weight-copy and centralisation red flags in code.
- V5: opponent-gap pass, demo video, final submission polish.
