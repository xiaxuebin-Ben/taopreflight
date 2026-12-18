# HackQuest Bittensor Global — plan (2026-12-16)

Event: https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon
$17,000 total. Prepare/submit by **2027-01-12 23:59 CST** (secondary sources:
final submission Jan 11–12). Official page now says dates to Jan 19 and
roster lock Jan 19 23:59 UTC+8 — treat Jan 12 as the real deadline, Jan 19
as buffer only. Checkpoints (secondary): proposal Nov 30–Dec 9 (missed,
not stated as eliminatory on official page), prototype Dec 13–22,
holiday break Dec 22–Jan 3.

## Tracks and prizes
- Track 1 Build a Subnet $11,000 (7k/2k/1k + 10×$100 community vote).
  Requires live testnet subnet + NetUID. Rejected: testnet TAO/faucet +
  mechanism credibility vs specialist teams; effort >> expected value.
- **Track 2 Tools & Infrastructure $3,000 (1.5k/1k + 5×$100 community
  vote). CHOSEN.** Judging (secondary summary): problem 10%, utility 25%,
  technical 25%, originality 10%, DX 15%, interoperability 15%.
- Track 3 Build with Subnets $3,000 (1.5k/1k + 5×$100). Judging: product
  20%, subnet use 20%, creativity 15%, technical 15%, UX 10%, advantage
  10%, growth 10%, +10 multi-subnet bonus. Rejected for now: real subnet
  inference (Chutes SN64) has no free tier since 2026-03-15; paid key =
  spending decision + demo would be BYOK/offline, weak "effective use".

Community $100 prizes are vote-decided = traffic-judged. Per Ben rule we
do not chase votes; judged 1st/2nd is the target, community is incidental.

## Opponents (Track 2, seen 2026-12-16)
Crowded with chain-monitoring and mechanism-simulation clones:
assay (743 tests, PyPI, GitHub Action, 132/132 subnets — strongest),
TaoPulse (live SCALE/RPC, MCP), Subnet Cost Observatory (MCP, live dTAO),
Subnet Sentinel, SubnetLab ×2, YumaSim, TaoCheck, TaoSentinel, TaoAudit,
SubnetScope, Subnet Pulse, KappaTrace, tensortape, SubnetLens, Fit Check,
Reproof, BrierNet. Only 2 judged paid places. Honest odds today: low,
~5–10% judged paid. Differentiation is the only path: **repo launch
audit** (our audit-tool asset) is not what the clones do — they read the
chain or simulate; we audit the code/docs/keys before registration.
assay is closest (mechanism behaviour reports + Action) but explicitly
does not rate/rank and needs an adapter per subnet.

## Product: TaoPreflight
32 weighted checks, 6 categories, evidence `file:line`, fix per finding,
MD/JSON/SARIF, CI gate `--min-score`, zero deps, no key/wallet/network.
V1 done 2026-12-16: good example 100.0/A, bad example 19.4/F (secret
flagged, value redacted), 6 unit tests.

Why this version loses (self-challenge):
1. Static regex checks can be gamed by keyword stuffing; assay measures
   behaviour, we measure presence. V2/V4 must add structural checks
   (AST: scoring actually feeds set_weights; timeout actually passed).
2. No real-subnet benchmark yet; scores unvalidated. V2: audit 10+ real
   public subnet repos, publish dated table, tune weights.
3. Self-audit false positives (fixtures + pattern definitions trigger
   SEC checks). V2: exclude examples/fixtures, allowlist with reasons.
4. No live demo URL, no video, no GitHub repo yet. V3.
5. No users. V3/V4: offer free preflight reports to Track 1 teams on
   HackQuest (genuine help, evidence-style), collect 1–3 real reports.

## V1–V5 schedule (to Jan 12)
- V1 Dec 16: CLI + 32 checks + examples + tests. DONE.
- V2 Dec 17–20: real-repo benchmark (10+ subnets), AST structural checks,
  false-positive fixes, weights tuned, benchmark table in README.
  Submit placeholder project on HackQuest once Ben registers (占位).
- V3 Dec 21–28: GitHub Action (action.yml), HTML report, PR diff mode,
  demo video draft, free reports to Track 1 teams.
- V4 Dec 29–Jan 5: adversarial pass — why we lose vs assay/TaoPulse,
  add gaming-pattern checks, fresh-clone judge test (3 commands, <2 min).
- V5 Jan 6–11: opponent-gap pass, README/pitch/video final, submit by
  Jan 11, buffer Jan 12. If deadline is really Jan 19, keep iterating
  daily and re-submit final Jan 18.
- Ranking/opponent watch: daily cron (see below); every watch compares
  new Track 2 projects vs our checklist and logs gaps in WATCHLOG.md.

## Submission format (official page)
Project overview + track; open-source GitHub repo with setup instructions
+ working prototype; demo video/walkthrough; short GTM pitch.
Testnet NetUID only for Track 1. Team 1–5, one project per person,
18+, worldwide subject to local law/sanctions. Pre-existing work must be
disclosed; only new work judged (we are new, disclosed in README).

## KYC / payout — FLAG
Official: USDC on-chain within 30 days of winner announcement, subject to
"standard KYC/sanctions verification"; recipient provides wallet address.
HackQuest privacy policy: KYC may require government-issued ID, proof of
address, tax ID. **No source found says passport specifically, and none
says China resident ID is accepted.** Ben has China resident ID, no
passport. Risk: if payout KYC vendor requires passport, prize cannot be
collected. Mitigation: ask HackQuest/Federation support in writing before
Jan 12 (Ben sends, draft in report); do not use anyone else's identity.
KYC appears to be winner-only, not needed to register/submit (one
competitor page states this; official page does not contradict).

## Signup blockers — Ben click steps (no signup done by Muse)
1. Open https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon
2. Click Sign up / Register. Choose GitHub (xiaxuebin-Ben) or email
   xiaxuebin@gmail.com. Do not use X. No password in chat.
3. Complete profile: name Ben Xia, location China/Beijing. Social fields:
   leave X blank; Telegram blank if optional (Ben has none).
4. On the hackathon page click Register/Join. Select solo (team of 1)
   or create team "TaoPreflight". Track: Track 2 Tools and Infrastructure.
5. Create project: name "TaoPreflight", one-liner from README title.
   GitHub repo link added after Ben creates repo (see below).
6. Wallet: only connect Ben's own USDC wallet if prompted; screenshot
   the prompt to Muse first if unsure which chain/address it wants.
7. Screenshot each step result to Muse; Muse fills all text fields
   from prepared copy, Ben only clicks/submits.

GitHub repo (Ben creates, Muse pushes — GitHub blanket-approved):
1. github.com → New repository → name `taopreflight`, Public, no README.
2. Add repo to GitHub App "Only select repositories" list (else push 403).
3. Tell Muse; Muse pushes ~/workspace/bittensor-hackquest.

## Ranking-watch cron spec
Owner goal: make-fun-ai-agent-bounties. Daily 09:40 CST to Jan 19:
search HackQuest Bittensor projects + web for new Track 2 entries,
compare vs assay/TaoPulse/TaoPreflight, append WATCHLOG.md, report only
material changes (new strong opponent, deadline/KYC clarification,
checkpoint notices). No X, no votes, no signup, no spending.
