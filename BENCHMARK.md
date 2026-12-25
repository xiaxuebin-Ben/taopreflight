# TaoPreflight real-repo benchmark — 2026-12-18, recalibrated 2026-12-19

Eight real public Bittensor subnet repositories, audited with TaoPreflight
(`python3 -m taopreflight <path> --format json`, 35 weighted checks).
Snapshot date for every repo: **2026-12-18** (same commit SHAs both runs).
First run 1.2.0 on 2026-12-18; AST false positives found there were fixed in
1.3.0 and the identical snapshots re-audited 2026-12-19. Table shows 1.3.0,
with the 1.2.0 score for comparison. This is a calibration exercise
for the tool, not a quality ranking of the subnets (see Limits).

## Results

| Subnet | Repo | Commit (branch, commit date) | Files scanned | Score /100 (1.3.0) | 1.2.0 | Grade | Failed checks |
|---|---|---|---|---|---|---|---|
| SN1 | [macrocosm-os/apex](https://github.com/macrocosm-os/apex) | `1ca51f65e3de` (main, 2026-12-11) | 166 | **93.4** | 90.7 | A | INC-01 |
| SN2 | [DaniLabsAI/subnet](https://github.com/DaniLabsAI/subnet) | `74710d8cc0a5` (main, 2026-12-17) | 55 | **80.5** | 77.9 | B | DOC-02, DOC-07, STR-01, AST-01, OPS-01 |
| SN3 | [unarbos/teutonic](https://github.com/unarbos/teutonic) | `edb30082cd03` (main, 2026-12-15) | 355 | **92.9** | 84.1 | A | DOC-02 |
| SN4 | [manifold-inc/targon](https://github.com/manifold-inc/targon) | `ea2ec08acb48` (main, 2026-12-05) | 56 | **68.1** | 68.1 | C | DOC-02, DOC-03, DOC-06, STR-05, INC-01, INC-02, INC-04, AST-01, AST-02 |
| SN12 | [backend-developers-ltd/ComputeHorde](https://github.com/backend-developers-ltd/ComputeHorde) | `be61dabafe58` (master, 2026-12-15) | 1081 | **88.9** | 86.3 | A | AST-01, SEC-01 |
| SN13 | [macrocosm-os/data-universe](https://github.com/macrocosm-os/data-universe) | `45adf5a142a1` (main, 2026-12-07) | 183 | **92.9** | 89.4 | A | INC-01 |
| SN14 | [latent-to/cacheon](https://github.com/latent-to/cacheon) | `177a97338608` (main, 2026-12-03) | 418 | **97.8** | 91.6 | A | — |
| SN15 | [ORO-AI/oro](https://github.com/ORO-AI/oro) | `6b63d706dbac` (main, 2026-12-11) | 168 | **98.2** | 92.0 | A | — |

Mean **89.1** (1.2.0: 85.0), median 92.9, range 68.1–98.2. Six of eight grade A.

Category averages (% of possible points): Reliability & operations 93.3,
Subnet structure 91.7, Security & keys 90.0, Documentation & onboarding
89.8, Developer experience 83.8, Incentive & gaming safety 86.3 (1.2.0: 71.4).

## Per-check fail rates (1.3.0, 2026-12-18 snapshots, n=8)

Fail counts from the table above. Checks not listed failed in 0/8 repos
(22 of 35). Reproduce with one command (clones the pinned commits,
audit itself offline, prints this table plus warn rates):

    python3 scripts/benchmark.py

| Check | Fail | Rate |
|---|---|---|
| AST-01 scoring feeds set_weights | 3/8 | 37.5% |
| DOC-02 README states commodity/problem | 3/8 | 37.5% |
| INC-01 explicit scoring function | 3/8 | 37.5% |
| AST-02 timeout bounds work | 1/8 | 12.5% |
| DOC-03 install steps | 1/8 | 12.5% |
| DOC-06 incentive explained | 1/8 | 12.5% |
| DOC-07 license file | 1/8 | 12.5% |
| INC-02 anti-gaming addressed | 1/8 | 12.5% |
| INC-04 score normalisation | 1/8 | 12.5% |
| OPS-01 logging present | 1/8 | 12.5% |
| SEC-01 no committed secrets | 1/8 | 12.5% |
| STR-01 miner code present | 1/8 | 12.5% |
| STR-05 automated tests | 1/8 | 12.5% |
| other 22 checks | 0/8 each | 0% |

Small n. One repo is 12.5 points. Read these as calibration signals,
not population rates.

False-positive accounting, hand-checked only: four surprising failures
were read in source (see Spot-checks). One was a likely false positive
(SEC-01 test-wallet fixture, 1 of 1 SEC-01 fails). Two were systematic
AST false negatives in 1.2.0 (AST-01 7/8 fail, AST-02 7/8 fail), fixed
in 1.3.0 (3/8 and 1/8). One AST-03 burn-script false positive, fixed.
No full-sample false-positive rate is claimed: only the four flagged
findings were hand-read, not all 280 check outcomes (35 x 8).

## Common failure patterns

Fail counts across the 8 repos:

- **AST-01 "scoring feeds set_weights" — 3/8 fail in 1.3.0** (7/8 in 1.2.0).
  Remaining fails are structural, not provenance misses: SN2 and SN12 have
  no `set_weights` call in parsed Python (split repos / task referenced but
  not in snapshot), SN4 is Go plus a Python weights-API passthrough
  (`req.weights`), which correctly does not count as scoring provenance.
- **AST-02 "timeout bounds miner/HTTP work" — 1/8 fail in 1.3.0** (7/8 in
  1.2.0). Only SN4 (Go) fails; its Go HTTP client does set a timeout, which
  a Python AST check cannot see.
- INC-01 "explicit scoring function name" — 3/8 (SN1, SN4, SN13).
- DOC-02 "README states commodity/problem" — 3/8 (SN2, SN3, SN4).
- One each: DOC-03, DOC-06, DOC-07 (no LICENSE, SN2), STR-01 (no miner
  code, SN2), STR-05 (no Python tests, SN4), INC-02, INC-04, OPS-01
  (SN2), SEC-01 (SN12). AST-03 passes everywhere in 1.3.0 (single-UID
  burn literal excluded; SN3 was the only 1.2.0 fail).

Warn counts: DX-04 no CHANGELOG 7/8, DX-03 no CONTRIBUTING 6/8,
STR-06 no CI workflow 4/8, OPS-04 no Dockerfile 3/8, SEC-04
shell/eval present 3/8. The changelog/contributing gap is real and
near-universal in this sample; it is also low-stakes, which is why those
checks are warn-only with small weights.

## Spot-checks: false positive vs real gap

Four surprising failures were read manually in the snapshot source.
No code from any cloned repo was run.

1. **SN12 SEC-01 (committed secrets) — likely false positive, low risk.**
   Evidence: `compute_horde/compute_horde/test_wallet.py:30` and `:35`
   (mnemonic-label pattern, values redacted here and in tool output).
   The file builds named *test* wallets (`test_misc`, `test_miner`,
   `test_validator`, with a unique tag under GitHub Actions) by
   regenerating cold/hot keys from hardcoded mnemonics. That reads as
   deterministic test fixtures, not production keys — but the auditor
   cannot know that, and a committed mnemonic is exactly what SEC-01
   exists to flag. Verdict: keep the check, add a narrow allowlist path
   for test-wallet fixtures (file name `test_*.py` / `*_test.py` or a
   tests directory) with the reason recorded, instead of the current
   examples/fixtures-only exclusion. Note the 6-point weight makes this
   single finding cost SN12 more than any other single check in the
   sample; if it is a fixture, SN12's "true" score is ~91, not 86.3.

2. **SN3 AST-03 (literal weight vector) — false positive in context.**
   Evidence: `scripts/hourly_burn_weights.py:83`, `weights=[1.0]` with
   `uids=[BURN_UID]`. The script's stated job is to push exactly one UID
   (the burn target) at 100% weight, with a metagraph sanity check on
   the burn UID first. A literal `[1.0]` is the mechanism, not hidden
   hardcoded miner weights. Verdict: AST-03 should ignore single-UID
   burn scripts (or `scripts/` ops tooling generally), or downgrade to
   warn when the literal is a single-element list paired with a named
   burn UID.

3. **AST-01 across SN13/SN14/SN15 (and SN2/SN12 "no set_weights call") —
   systematic false negatives.** SN13 `neurons/validator.py` `set_weights()`
   plainly derives weights from scores (`scores = scorer.get_scores_for_weights()`
   → `raw_weights = normalize(scores)` → burn → `process_weights_for_netuid`
   → chain submit), but the chain passes through tuple unpacking
   (`processed_weight_uids, processed_weights = ...`), which the
   name-tracking AST pass does not follow. SN15 `subnet/validator/weight_setter.py`
   builds weights from epoch-pinned standings in one method and submits
   via `_submit_weights(uids, weights)` in another; the generic parameter
   names carry no scoring provenance within one function. SN14 wraps
   submission in its own `chain.set_weights(..., weights_by_hotkey=...)`.
   SN12 submits from a Celery task (`do_set_weights`); SN2 computes
   candidate weights with `weights_submitted`/`chain_writes` false in
   tests, i.e. this repo may genuinely not write weights (validator-only
   split; its description says miners use a separate kit). Verdict: AST-01
   as implemented measures "scoring provenance is traceable by variable
   name inside one file", which modern subnet code (wrappers, tuple
   unpacking, cross-method state) routinely breaks. 7/8 failing
   (only SN1 passes) means the check currently
   adds noise, not signal, at weight 4.

4. **AST-02 across SN1/SN15 — false negatives from a dated query model.**
   The check wants `timeout=` on a `query`/`forward`/`dendrite` call.
   SN1 passes timeouts through an HTTP client (`ClientTimeout(total=...)`,
   `httpx.AsyncClient(timeout=...)`); SN15 runs miner work in a sandbox
   envelope with process-join timeouts. Neither uses the classic
   dendrite-query shape the check assumes. Only SN13 passes AST-02.
   Verdict: accept timeout evidence on HTTP client construction,
   `asyncio.wait_for`, and process/sandbox joins, or rename the check to
   what it actually verifies.

Two structural (not per-check) miscalibrations:

- **SN4 targon (68.1, C, lowest) is a Go repo** (`go.mod`, `cmd/`,
  `internal/`). Python-shaped checks (STR-05 Python tests, INC-01
  `def score...`, AST checks) cannot pass in Go, so the score partly
  measures language choice. TaoPreflight should detect a non-Python
  subnet and either skip Python-only checks (renormalising the score)
  or state "Python subnets only" up front.
- **SN2 (77.9, B) is a validator-only split repo** by design (miner kit
  is separate, per its repo description), so STR-01 and AST-01 fail
  structurally. A split-repo subnet will always score below a monorepo
  of equal quality. The report should let a repo declare its role
  (miner / validator / both / library) and score against that role.

## Calibration verdict (honest)

Scores are **compressed at the top, not too low**: five As, mean 85.0,
for repos that simultaneously fail the two structural checks almost
universally. Keyword-presence checks saturate on any mature repo —
presence of the word "timeout" or "sybil" is weak evidence — while the
AST checks that were meant to add rigour mostly false-negative for
structural reasons above. Net effect: the current score separates
"has docs/tests/CI/logging" (real, but table stakes) far better than
"incentive mechanism is sound" (the thing a launch audit most wants to
say). Rank order within this sample should not be trusted beyond
coarse bands. Fixes that would most improve calibration, in order:
(1) AST-01 provenance through tuple unpacking and one level of wrapper
calls, or downgrade to warn until then; (2) AST-02 accept HTTP/asyncio/
sandbox timeouts; (3) language + repo-role detection with score
renormalisation; (4) SEC-01 test-fixture allowlist; (5) AST-03 burn
exception. DOC-02's keyword list (problem/commodity/market/why/overview)
also missed 3 READMEs that do describe their subnet in other words —
widen or drop to warn.

What the benchmark does support: the tool runs cleanly on 55–1,081-file
real repos, finds the near-universal DX gaps (changelog/contributing/CI),
and its evidence citations (`file:line`) were accurate in every
spot-check — the findings pointed at real lines; the interpretation is
what needs work.

## 1.3.0 recalibration (2026-12-19)

Fixes shipped from the spot-checks above: AST-01 provenance follows tuple
unpacking, attribute weights (`plan.normalized_weights`), weight-building
calls (normalize / process_weights / standings), and submit wrappers
(`_submit_weights`, `chain.set_weights`); a bare `req.weights` API
passthrough does not count. AST-02 accepts timeouts on HTTP clients/verbs,
`ClientTimeout`/`Timeout` objects, `asyncio.wait_for`, process/thread
join/wait, and socket `settimeout`; test, `.github/`, and `scripts/` files
no longer count as AST evidence. AST-03 ignores single-UID burn literals.
Regression tests cover each shape plus negatives (literal weights via a
variable, timeout only in tests). Good example still 100.0, bad example
still 20.4, keyword-stuffing still fails all three AST checks.

Honest remainder: scores rose because false negatives were removed, which
also compresses the top further (SN14/SN15 now fail nothing). The checks
still cannot distinguish a good mechanism from a present one, SN4's Go
stack is still penalised by Python-shaped checks, and split repos (SN2,
SN12) still fail AST-01 structurally. Language/role detection with score
renormalisation and the SEC-01 test-fixture allowlist remain open.

## Method and limits

- Repos (candidates verified 2026-12-18): SN1 macrocosm-os/apex,
  SN2 DaniLabsAI/subnet, SN3 unarbos/teutonic, SN4 manifold-inc/targon,
  SN12 backend-developers-ltd/ComputeHorde, SN13 macrocosm-os/data-universe,
  SN14 latent-to/cacheon, SN15 ORO-AI/oro. All eight fetched
  successfully; no substitutions needed.
- Fetch method: `git clone --depth 1` was blocked by this environment's
  egress proxy (connection died during ref listing, all 8). Snapshots
  were instead taken as GitHub tarballs at the exact HEAD commit SHA of
  each default branch (SHA recorded in the table), extracted under
  `/tmp/tao-bench/`. Content audited is identical to a depth-1 clone of
  that commit; `.git` history was not present, and no check uses it.
- Static checks only. No code from any audited repo was executed,
  imported, or installed. No keys, wallets, or network calls by the
  auditor itself.
- One snapshot per repo on one date; scores will drift as repos change.
  Subnet numbers are as labelled by the repos/search result, not
  independently verified on-chain.
- **Not a quality ranking.** A high score means launch-readiness
  artefacts are present and findable by static checks; it says nothing
  about whether the incentive mechanism is good, the team is honest, or
  the subnet is worth registering on. A low score can mean a split
  repo, a non-Python stack, or docs that live outside the repo.
- Sample is 8 of 100+ subnets, biased to well-known ones; failure
  rates here do not estimate failure rates across all subnets.
