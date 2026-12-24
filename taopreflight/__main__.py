import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import CHECK_CATALOG, audit, diff_reports, render_html, render_markdown, render_sarif
from .probe import DEFAULT_ENDPOINT, probe_endpoint, render_probe_markdown
from .weights import (check_weights, load_weights_file, render_fix_markdown,
                      render_weights_markdown, simulate_weights)


def probe_main(argv) -> int:
    """`taopreflight probe [--endpoint URL]` — the only network command.
    Read-only JSON-RPC liveness + epoch fingerprint of a public Subtensor
    endpoint. Exit 0 reachable, 2 unreachable/invalid. The audit and
    weights paths never call this."""
    ap = argparse.ArgumentParser(
        prog="taopreflight probe",
        description="Read-only probe of a public Subtensor endpoint: "
                    "chain, head block, sync state, epoch fingerprint. "
                    "No wallet, no key, no transaction. This is the only "
                    "TaoPreflight command that uses the network, and only "
                    "when you run it.")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT,
                    help=f"http(s) JSON-RPC endpoint (default {DEFAULT_ENDPOINT})")
    ap.add_argument("--timeout", type=float, default=10.0,
                    help="per-call timeout in seconds (default 10)")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    args = ap.parse_args(argv)
    try:
        result = probe_endpoint(args.endpoint, timeout=args.timeout)
    except Exception as exc:  # unreachable endpoint is a finding, not a crash
        print(f"probe failed: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.format == "json"
          else render_probe_markdown(result))
    return 0


def weights_main(argv) -> int:
    """`taopreflight weights <file.json> [--prev <file.json>]` — runtime
    gate for the vector about to reach set_weights. Exit 1 on any fail
    (or any warn with --strict), 2 on unreadable/invalid input."""
    ap = argparse.ArgumentParser(
        prog="taopreflight weights",
        description="Check a weight vector before set_weights: duplicate "
                    "UIDs, NaN/negative weights, single-miner concentration, "
                    "churn vs the previous epoch. No keys, no network.")
    ap.add_argument("file", help="weights JSON: {uids, weights}, "
                                 "[{uid, weight}], or {uid: weight}")
    ap.add_argument("--prev", metavar="FILE.json",
                    help="previous epoch's vector, for churn comparison")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", help="write report to this file instead of stdout")
    ap.add_argument("--max-share", type=float, default=0.5,
                    help="fail if one UID holds more than this share (default 0.5)")
    ap.add_argument("--max-churn", type=float, default=0.5,
                    help="fail if more than this share of emissions moved "
                         "vs --prev (default 0.5)")
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 on warnings too, not only failures")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--fix", action="store_true",
                      help="repair the vector: merge duplicate UIDs, drop "
                           "NaN/infinite/negative weights, normalise, cap "
                           "concentration at --max-share and redistribute; "
                           "prints every change plus the fixed JSON")
    mode.add_argument("--simulate", action="store_true",
                      help="dry-run preview of --fix: before/after top "
                           "share, effective miners and churn; writes nothing")
    ap.add_argument("--fix-out", metavar="FILE.json",
                    help="with --fix, write the fixed vector JSON to this file")
    args = ap.parse_args(argv)
    if args.fix_out and not args.fix:
        ap.error("--fix-out requires --fix (use --simulate for a dry run)")
    try:
        data = load_weights_file(args.file)
        prev = load_weights_file(args.prev) if args.prev else None
        if args.fix or args.simulate:
            sim = simulate_weights(data, prev, target=args.file,
                                   max_share=args.max_share,
                                   max_churn=args.max_churn)
            rep = sim["after"]
            if args.format == "json":
                payload = {"tool": "taopreflight", "mode": "weights",
                           "simulated": bool(args.simulate),
                           "before": sim["before"].to_dict(),
                           "after": rep.to_dict(),
                           "fix": sim["fix"].to_dict()}
                out = json.dumps(payload, indent=2)
            else:
                out = (render_weights_markdown(sim["before"]) + "\n"
                       + render_fix_markdown(sim, simulated=bool(args.simulate)))
            if args.fix and args.fix_out:
                Path(args.fix_out).write_text(
                    json.dumps(sim["fix"].vector, indent=2) + "\n",
                    encoding="utf-8")
                out += f"\nfixed vector -> {args.fix_out}\n"
        else:
            rep = check_weights(data, prev, target=args.file,
                                max_share=args.max_share,
                                max_churn=args.max_churn)
            out = (json.dumps(rep.to_dict(), indent=2) if args.format == "json"
                   else render_weights_markdown(rep))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
        print(f"{'OK' if rep.ok else 'DO NOT SUBMIT'} -> {args.out}")
    else:
        print(out)
    if not rep.ok:
        return 1
    if args.strict and any(c.status == "warn" for c in rep.checks):
        return 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "weights":
        return weights_main(argv[1:])
    if argv and argv[0] == "probe":
        return probe_main(argv[1:])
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
    ap.add_argument("--baseline", metavar="REPORT.json",
                    help="compare against a saved JSON report; prints score delta, "
                         "fixed and regressed checks (JSON)")
    ap.add_argument("--ignore", metavar="IDS", default="",
                    help="comma-separated check IDs to downgrade to warn "
                         "(also read from taopreflight.toml [tool.taopreflight] ignore)")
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
    ignore = {x.strip().upper() for x in args.ignore.split(",") if x.strip()}
    cfg = Path(args.path) / "taopreflight.toml"
    if cfg.is_file():
        try:
            import tomllib
            data = tomllib.loads(cfg.read_text(encoding="utf-8"))
            ignore |= {str(x).upper() for x in
                       data.get("tool", {}).get("taopreflight", {}).get("ignore", [])}
        except Exception as exc:  # config must never break the audit
            print(f"warning: ignoring bad taopreflight.toml: {exc}", file=sys.stderr)
    try:
        rep = audit(args.path, ignore=ignore or None)
    except NotADirectoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.baseline:
        old = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        print(json.dumps(diff_reports(old, rep), indent=2))
        return 1 if rep.score < args.min_score else 0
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
