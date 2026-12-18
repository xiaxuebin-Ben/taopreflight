import argparse
import json
import sys
from pathlib import Path

from .audit import audit, render_html, render_markdown, render_sarif


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="taopreflight",
                                 description="Launch-readiness audit for a Bittensor subnet repo. No keys, no network.")
    ap.add_argument("path", help="path to subnet repository")
    ap.add_argument("--format", choices=["md", "json", "sarif", "html"], default="md")
    ap.add_argument("--out", help="write report to this file instead of stdout")
    ap.add_argument("--min-score", type=float, default=0,
                    help="exit 1 if score is below this (for CI gates)")
    args = ap.parse_args(argv)
    rep = audit(args.path)
    out = {"md": render_markdown(rep),
           "json": json.dumps(rep.to_dict(), indent=2),
           "sarif": render_sarif(rep),
           "html": render_html(rep)}[args.format]
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
        print(f"score {rep.score:.1f}/100 grade {rep.grade} -> {args.out}")
    else:
        print(out)
    return 1 if rep.score < args.min_score else 0


if __name__ == "__main__":
    sys.exit(main())
