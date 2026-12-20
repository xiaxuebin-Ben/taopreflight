#!/usr/bin/env python3
"""Reproduce BENCHMARK.md: audit pinned public subnet repos.

Clones each repo at the pinned commit into a temp dir (network needed
for the clone only; the audit itself is offline), runs TaoPreflight,
and prints a Markdown table. No cloned code is executed.

Usage: python3 scripts/benchmark.py [--keep DIR]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from taopreflight import audit  # noqa: E402

REPOS = [
    ("SN1", "macrocosm-os/apex", "1ca51f65e3de"),
    ("SN2", "DaniLabsAI/subnet", "74710d8cc0a5"),
    ("SN3", "unarbos/teutonic", "edb30082cd03"),
    ("SN4", "manifold-inc/targon", "ea2ec08acb48"),
    ("SN12", "backend-developers-ltd/ComputeHorde", "be61dabafe58"),
    ("SN13", "macrocosm-os/data-universe", "45adf5a142a1"),
    ("SN14", "latent-to/cacheon", "177a97338608"),
    ("SN15", "ORO-AI/oro", "6b63d706dbac"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", help="directory to keep clones in (default: temp)")
    args = ap.parse_args()
    base = Path(args.keep) if args.keep else Path(tempfile.mkdtemp(prefix="tp-bench-"))
    base.mkdir(parents=True, exist_ok=True)
    print("| Subnet | Repo | Commit | Files | Score | Grade | Failed checks |")
    print("|---|---|---|---|---|---|---|")
    scores = []
    for sn, repo, sha in REPOS:
        dest = base / repo.replace("/", "__")
        if not dest.exists():
            subprocess.run(["git", "clone", "--quiet",
                            f"https://github.com/{repo}.git", str(dest)], check=True)
            subprocess.run(["git", "-C", str(dest), "checkout", "--quiet", sha],
                           check=True)
        rep = audit(dest)
        scores.append(rep.score)
        failed = ", ".join(c.id for c in rep.checks if c.status == "fail") or "—"
        print(f"| {sn} | {repo} | `{sha}` | {rep.files_scanned} | "
              f"**{rep.score:.1f}** | {rep.grade} | {failed} |")
    print(f"\nMean {sum(scores)/len(scores):.1f} over {len(scores)} repos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
