import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import CHECK_CATALOG, audit, render_html, render_markdown, render_sarif


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="taopreflight",
        description="Launch-readiness audit for a Bittensor subnet repo. "
                    "35 weighted checks, evidence-linked score. No keys, no network.")
    ap.add_argument("path", nargs="?", help="path to subnet repository")
    ap.add_argument("--format", choices=["md", "json", "sarif", "html"], default="md",
                    help="report format (default: md)")
    ap.add_argument("--out", help="write report to this file instead of stdout")
    ap.add_argument("--min-score", type=float, default=0,
                    help="exit 1 if score is below this (for CI gates)")
    ap.add_argument("--list-checks", action="store_true",
                    help="list all 35 checks with category and weight, then exit")
    ap.add_argument("--version", action="version",
                    version=f"taopreflight {__version__}")
    args = ap.parse_args(argv)
    if args.list_checks:
        total = sum(w for *_x, w in CHECK_CATALOG)
        print(f"TaoPreflight {__version__} — {len(CHECK_CATALOG)} checks, {total} points")
        cat = None
        for cid, category, title, weight in CHECK_CATALOG:
            if category != cat:
                cat = category
                print(f"\n{cat}")
            print(f"  {cid}  ({weight} pts)  {title}")
        return 0
    if not args.path:
        ap.error("path is required (or use --list-checks)")
    try:
        rep = audit(args.path)
    except NotADirectoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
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
