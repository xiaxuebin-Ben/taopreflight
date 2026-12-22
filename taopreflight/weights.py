"""Runtime weight-vector checks: the last gate before set_weights.

The repo audit checks that scoring code exists. This module checks the
vector that code actually produced, in the same evidence-linked style:
every finding names the offending UID or states the measured value.

Accepted JSON shapes (what validators already dump for debugging):
  {"uids": [1, 2], "weights": [0.6, 0.4]}
  [{"uid": 1, "weight": 0.6}, {"uid": 2, "weight": 0.4}]
  {"1": 0.6, "2": 0.4}
  {"weights": {"1": 0.6, "2": 0.4}}

Zero dependencies, no keys, no network. It never submits anything;
it only says whether a vector looks safe to submit.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .audit import Check

CATEGORY = "Runtime weight vector"


@dataclass
class WeightReport:
    target: str
    checks: list[Check] = field(default_factory=list)
    entries: int = 0
    total: float = 0.0
    top_uid: int | None = None
    top_share: float = 0.0
    effective_miners: float = 0.0  # 1 / sum(share^2); 1.0 = one miner takes all
    churn: float | None = None     # total-variation distance vs prev, 0..1

    @property
    def ok(self) -> bool:
        return all(c.status != "fail" for c in self.checks)

    def to_dict(self) -> dict:
        return {
            "tool": "taopreflight",
            "mode": "weights",
            "target": self.target,
            "ok": self.ok,
            "entries": self.entries,
            "total": round(self.total, 6),
            "top_uid": self.top_uid,
            "top_share": round(self.top_share, 6),
            "effective_miners": round(self.effective_miners, 2),
            "churn": None if self.churn is None else round(self.churn, 6),
            "checks": [asdict(c) | {"earned": c.earned} for c in self.checks],
            "disclaimer": "Runtime weight-vector sanity check. Not a security audit, "
                          "not financial advice, does not rate incentive quality.",
        }


def parse_weights(data) -> list[tuple[object, object]]:
    """Normalise any accepted shape to [(uid, weight), ...] raw pairs.

    Values are returned unvalidated on purpose: reporting a NaN or a
    string weight as evidence beats crashing on it.
    """
    if isinstance(data, dict) and "uids" in data and "weights" in data:
        uids, weights = data["uids"], data["weights"]
        if not isinstance(uids, list) or not isinstance(weights, list):
            raise ValueError("'uids' and 'weights' must both be lists")
        if len(uids) != len(weights):
            raise ValueError(
                f"uids/weights length mismatch: {len(uids)} vs {len(weights)}")
        return list(zip(uids, weights))
    if isinstance(data, dict) and isinstance(data.get("weights"), dict):
        data = data["weights"]
    if isinstance(data, dict):
        return list(data.items())
    if isinstance(data, list):
        pairs = []
        for i, row in enumerate(data):
            if not isinstance(row, dict) or "uid" not in row or "weight" not in row:
                raise ValueError(f"entry {i} is not an object with uid and weight")
            pairs.append((row["uid"], row["weight"]))
        return pairs
    raise ValueError("expected {uids, weights}, [{uid, weight}], or {uid: weight}")


def load_weights_file(path: str | Path):
    text = Path(path).read_text(encoding="utf-8")
    # Python json accepts NaN/Infinity literals; keep them so WGT-02 can
    # flag the exact UID instead of dying at parse time.
    return json.loads(text)


def _uid_key(uid):
    """Hashable, type-tagged key so 1, '1' and 1.0 count as one UID."""
    if isinstance(uid, bool):
        return ("bad", repr(uid))
    if isinstance(uid, int):
        return ("uid", uid)
    if isinstance(uid, float) and uid.is_integer():
        return ("uid", int(uid))
    if isinstance(uid, str) and uid.strip().lstrip("-").isdigit():
        return ("uid", int(uid))
    return ("bad", repr(uid))


def check_weights(data, prev=None, *, target: str = "<weights>",
                  max_share: float = 0.5, warn_share: float = 0.35,
                  max_churn: float = 0.5, warn_churn: float = 0.25) -> WeightReport:
    pairs = parse_weights(data)
    rep = WeightReport(target=target, entries=len(pairs))

    def add(cid, title, status, evidence, fix):
        rep.checks.append(Check(cid, CATEGORY, title, 1, status, evidence, fix))

    # WGT-01 duplicate / malformed UIDs
    seen: dict = {}
    dupes, bad_uids = [], []
    for uid, _w in pairs:
        key = _uid_key(uid)
        if key[0] == "bad" or key[1] < 0:
            bad_uids.append(repr(uid))
        elif key in seen:
            dupes.append(str(key[1]))
        seen[key] = True
    if dupes or bad_uids:
        bits = []
        if dupes:
            bits.append("duplicate UID(s): " + ", ".join(sorted(set(dupes))))
        if bad_uids:
            bits.append("invalid UID(s): " + ", ".join(bad_uids[:5]))
        add("WGT-01", "No duplicate or invalid UIDs", "fail", "; ".join(bits),
            "Merge duplicates before submit; the chain keeps only one entry per UID, "
            "so the rest of that miner's weight silently vanishes.")
    else:
        add("WGT-01", "No duplicate or invalid UIDs", "pass",
            f"{len(pairs)} entries, all UIDs unique", "Keep UIDs unique per epoch.")

    # WGT-02 finite, non-negative, numeric weights
    clean: dict[int, float] = {}
    problems = []
    for uid, w in pairs:
        key = _uid_key(uid)
        label = key[1] if key[0] == "uid" else repr(uid)
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            problems.append(f"UID {label}: non-numeric weight {w!r}")
        elif math.isnan(w):
            problems.append(f"UID {label}: NaN weight")
        elif math.isinf(w):
            problems.append(f"UID {label}: infinite weight")
        elif w < 0:
            problems.append(f"UID {label}: negative weight {w}")
        elif key[0] == "uid" and key[1] >= 0:
            clean[key[1]] = clean.get(key[1], 0.0) + float(w)
    if problems:
        add("WGT-02", "Weights finite and non-negative", "fail",
            "; ".join(problems[:5]),
            "Clip/replace bad scores before normalising; one NaN can zero or "
            "corrupt the whole epoch's emissions.")
    else:
        add("WGT-02", "Weights finite and non-negative", "pass",
            "all weights numeric, finite, >= 0",
            "Keep a finite/non-negative guard after scoring.")

    # WGT-03 non-empty, positive total, normalised
    rep.total = sum(clean.values())
    if not pairs or rep.total <= 0:
        add("WGT-03", "Vector non-empty with positive total", "fail",
            f"{len(pairs)} entries, total {rep.total:g}",
            "An empty/all-zero vector pays nobody; fall back to the previous "
            "epoch or a burn UID instead of submitting zeros.")
    elif abs(rep.total - 1.0) > 0.01:
        add("WGT-03", "Vector non-empty with positive total", "warn",
            f"total {rep.total:.6g}, not normalised to 1",
            "Normalise before submit so shares you reviewed are shares paid.")
    else:
        add("WGT-03", "Vector non-empty with positive total", "pass",
            f"total {rep.total:.6g} across {len(clean)} UID(s)",
            "Keep normalising to 1 before submit.")

    # WGT-04 single-miner concentration
    if rep.total > 0:
        shares = {u: w / rep.total for u, w in clean.items()}
        rep.top_uid, rep.top_share = max(shares.items(), key=lambda kv: kv[1])
        rep.effective_miners = 1.0 / sum(s * s for s in shares.values())
        ev = (f"top UID {rep.top_uid} holds {rep.top_share:.1%} of weight; "
              f"effective miners {rep.effective_miners:.1f} of {len(clean)}")
        if rep.top_share > max_share:
            add("WGT-04", "No single-miner concentration", "fail", ev,
                f"Cap any miner at {max_share:.0%} (clip then renormalise), or "
                "document why one miner legitimately takes most emissions.")
        elif rep.top_share > warn_share:
            add("WGT-04", "No single-miner concentration", "warn", ev,
                f"Above {warn_share:.0%} for one miner; check for score bugs, "
                "Sybil clusters, or a copied weight vector.")
        else:
            add("WGT-04", "No single-miner concentration", "pass", ev,
                "Keep a per-miner cap in the scoring path.")
    else:
        add("WGT-04", "No single-miner concentration", "fail",
            "no positive weight to measure concentration on",
            "Fix WGT-03 first; concentration is undefined on a zero vector.")

    # WGT-05 churn vs previous epoch
    if prev is None:
        add("WGT-05", "Churn vs previous epoch bounded", "warn",
            "no previous vector supplied (--prev), churn not measured",
            "Pass last epoch's vector with --prev so a scoring bug that "
            "reshuffles all emissions is caught before submit.")
    else:
        prev_clean: dict[int, float] = {}
        for uid, w in parse_weights(prev):
            key = _uid_key(uid)
            if (key[0] == "uid" and isinstance(w, (int, float))
                    and not isinstance(w, bool) and math.isfinite(w) and w >= 0):
                prev_clean[key[1]] = prev_clean.get(key[1], 0.0) + float(w)
        prev_total = sum(prev_clean.values())
        if rep.total <= 0 or prev_total <= 0:
            add("WGT-05", "Churn vs previous epoch bounded", "fail",
                "current or previous total is zero; churn undefined",
                "Do not submit after a zero epoch without a manual review.")
        else:
            cur = {u: w / rep.total for u, w in clean.items()}
            old = {u: w / prev_total for u, w in prev_clean.items()}
            rep.churn = 0.5 * sum(
                abs(cur.get(u, 0.0) - old.get(u, 0.0))
                for u in set(cur) | set(old))
            entered = sorted(set(cur) - set(old))
            dropped = sorted(set(old) - set(cur))
            biggest = max(set(cur) | set(old),
                          key=lambda u: abs(cur.get(u, 0.0) - old.get(u, 0.0)))
            ev = (f"churn {rep.churn:.1%} of emissions moved; "
                  f"{len(entered)} UID(s) entered, {len(dropped)} dropped; "
                  f"largest swing UID {biggest} "
                  f"{old.get(biggest, 0.0):.1%} -> {cur.get(biggest, 0.0):.1%}")
            if rep.churn > max_churn:
                add("WGT-05", "Churn vs previous epoch bounded", "fail", ev,
                    f"More than {max_churn:.0%} of emissions moved in one epoch; "
                    "verify scoring inputs before submitting, or smooth weights "
                    "across epochs (EMA) so one bad epoch cannot flip payouts.")
            elif rep.churn > warn_churn:
                add("WGT-05", "Churn vs previous epoch bounded", "warn", ev,
                    "Large epoch-over-epoch move; eyeball the biggest swingers "
                    "before submit.")
            else:
                add("WGT-05", "Churn vs previous epoch bounded", "pass", ev,
                    "Keep comparing against the previous epoch.")
    return rep


def render_weights_markdown(rep: WeightReport) -> str:
    counts = {k: sum(1 for c in rep.checks if c.status == k)
              for k in ("pass", "warn", "fail")}
    verdict = "OK to submit" if rep.ok else "DO NOT SUBMIT"
    lines = [
        f"# TaoPreflight weights report — {rep.target}",
        "",
        f"**{verdict}** · {rep.entries} entries · total {rep.total:.6g} · "
        f"{counts['pass']} pass / {counts['warn']} warn / {counts['fail']} fail",
        "",
    ]
    order = {"fail": 0, "warn": 1, "pass": 2}
    for c in sorted(rep.checks, key=lambda c: (order[c.status], c.id)):
        lines.append(f"- **[{c.status.upper()}] {c.id} {c.title}** — "
                     f"evidence: `{c.evidence}`. Fix: {c.fix}")
    lines += ["", f"_{rep.to_dict()['disclaimer']}_", ""]
    return "\n".join(lines)


@dataclass
class FixResult:
    """A repaired vector plus an audit trail of every change made."""
    vector: dict                     # {"uids": [...], "weights": [...]}
    changes: list[str] = field(default_factory=list)
    capped: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"vector": self.vector, "changes": self.changes,
                "capped_uids": self.capped}


def fix_weights(data, *, max_share: float = 0.5) -> FixResult:
    """Repair a weight vector instead of only reporting on it.

    Merges duplicate UIDs (summing), drops invalid UIDs and
    NaN/infinite/negative/non-numeric weights, drops zero entries,
    normalises to 1, then caps any miner above ``max_share`` and
    redistributes the excess to the rest in proportion to their
    current shares (repeated until nobody is over the cap, a
    water-filling pass). Every change is recorded. Raises ValueError
    when nothing salvageable remains — an all-zero vector needs a
    human decision (previous epoch or burn UID), not a silent fix.
    """
    if not 0 < max_share <= 1:
        raise ValueError("max_share must be in (0, 1]")
    pairs = parse_weights(data)
    changes: list[str] = []
    merged: dict[int, float] = {}
    counts: dict[int, int] = {}
    for uid, w in pairs:
        key = _uid_key(uid)
        if key[0] == "bad" or key[1] < 0:
            changes.append(f"dropped invalid UID {uid!r}")
            continue
        label = key[1]
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            changes.append(f"dropped UID {label}: non-numeric weight {w!r}")
        elif math.isnan(w):
            changes.append(f"dropped UID {label}: NaN weight")
        elif math.isinf(w):
            changes.append(f"dropped UID {label}: infinite weight")
        elif w < 0:
            changes.append(f"dropped UID {label}: negative weight {w:g}")
        else:
            merged[label] = merged.get(label, 0.0) + float(w)
            counts[label] = counts.get(label, 0) + 1
    for uid in sorted(counts):
        if counts[uid] > 1:
            changes.append(
                f"merged {counts[uid]} entries for UID {uid} "
                f"(summed to {merged[uid]:.6g})")
    zeros = sorted(u for u, w in merged.items() if w == 0)
    for uid in zeros:
        del merged[uid]
        changes.append(f"dropped UID {uid}: zero weight")
    total = sum(merged.values())
    if not merged or total <= 0:
        raise ValueError(
            "nothing salvageable: no positive finite weight remains; "
            "fall back to the previous epoch or a burn UID by hand")
    if abs(total - 1.0) > 1e-9:
        changes.append(f"normalised total {total:.6g} -> 1")
    shares = {u: w / total for u, w in merged.items()}

    capped: list[int] = []
    if len(shares) * max_share < 1.0 - 1e-12:
        changes.append(
            f"cap {max_share:.0%} unreachable with {len(shares)} miner(s); "
            "left concentration as-is for manual review")
    else:
        fixed: set[int] = set()
        while True:
            over = [u for u, s in shares.items()
                    if u not in fixed and s > max_share + 1e-12]
            if not over:
                break
            excess = 0.0
            for uid in over:
                excess += shares[uid] - max_share
                changes.append(
                    f"capped UID {uid} {shares[uid]:.1%} -> {max_share:.1%}")
                shares[uid] = max_share
                fixed.add(uid)
                capped.append(uid)
            rest = [u for u in shares if u not in fixed]
            rest_total = sum(shares[u] for u in rest)
            if excess > 0 and rest:
                for uid in rest:
                    # proportional to current share; equal split if rest is 0
                    add = (excess * shares[uid] / rest_total
                           if rest_total > 0 else excess / len(rest))
                    shares[uid] += add
                changes.append(
                    f"redistributed {excess:.1%} to {len(rest)} uncapped "
                    "miner(s) in proportion to their shares")
    if not changes:
        changes.append("no changes needed; vector already clean")

    uids = sorted(shares)
    weights = [round(shares[u], 6) for u in uids]
    drift = round(1.0 - sum(weights), 6)
    if drift and weights:
        top = max(range(len(weights)), key=lambda i: weights[i])
        weights[top] = round(weights[top] + drift, 6)
    return FixResult({"uids": uids, "weights": weights}, changes, capped)


def simulate_weights(data, prev=None, *, target: str = "<weights>",
                     max_share: float = 0.5,
                     max_churn: float = 0.5) -> dict:
    """Dry-run preview of --fix: before/after metrics, writes nothing."""
    before = check_weights(data, prev, target=target,
                           max_share=max_share, max_churn=max_churn)
    fix = fix_weights(data, max_share=max_share)
    after = check_weights(fix.vector, prev, target=target + " (fixed)",
                          max_share=max_share, max_churn=max_churn)
    return {"before": before, "after": after, "fix": fix}


def render_fix_markdown(sim: dict, *, simulated: bool) -> str:
    before, after, fix = sim["before"], sim["after"], sim["fix"]
    head = ("simulate (dry run, nothing written)" if simulated
            else "fix applied")
    def churn(rep):
        return "n/a (no --prev)" if rep.churn is None else f"{rep.churn:.1%}"
    lines = [
        f"## TaoPreflight weights {head}",
        "",
        "| metric | before | after |",
        "|---|---|---|",
        f"| verdict | {'OK' if before.ok else 'DO NOT SUBMIT'} | "
        f"{'OK' if after.ok else 'DO NOT SUBMIT'} |",
        f"| entries | {before.entries} | {after.entries} |",
        f"| total | {before.total:.6g} | {after.total:.6g} |",
        f"| top share | {before.top_share:.1%} (UID {before.top_uid}) | "
        f"{after.top_share:.1%} (UID {after.top_uid}) |",
        f"| effective miners | {before.effective_miners:.1f} | "
        f"{after.effective_miners:.1f} |",
        f"| churn vs prev | {churn(before)} | {churn(after)} |",
        "",
        "Changes:",
    ]
    lines += [f"- {c}" for c in fix.changes]
    lines += ["", "Fixed vector:", "",
              "```json", json.dumps(fix.vector), "```", ""]
    return "\n".join(lines)
