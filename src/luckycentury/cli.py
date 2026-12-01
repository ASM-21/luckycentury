"""Command line interface: ``luckycentury build``, ``luckycentury validate``, ``luckycentury coverage``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .panel import DEFAULT_PANEL_FILENAME, build_panel, save_panel
from .registry import SOURCES, fetch
from .schema import coverage_frame
from .validate import render_markdown, run


def _cache_dir(args) -> Path | None:
    return Path(args.cache_dir) if args.cache_dir else None


def cmd_fetch(args) -> int:
    unknown = [k for k in args.keys if k not in SOURCES]
    if unknown:
        print(f"unknown source keys: {unknown}; known: {list(SOURCES)}", file=sys.stderr)
        return 2
    failed = []
    for key in args.keys or list(SOURCES):
        try:
            path = fetch(key, cache_dir=_cache_dir(args), verify=not args.no_verify)
            print(f"ok    {key:12s} {path}")
        except Exception as exc:  # noqa: BLE001
            failed.append(key)
            print(f"FAIL  {key:12s} {exc}", file=sys.stderr)
    # A failed fetch used to print a warning and exit 0, so a fresh clone with a
    # drifted upstream file looked like it had worked. It now fails the command.
    return 1 if failed else 0


def cmd_build(args) -> int:
    panel = build_panel(cache_dir=_cache_dir(args))
    out = Path(args.out or Path("build") / DEFAULT_PANEL_FILENAME)
    save_panel(panel, out)
    print(f"wrote {len(panel):,} rows to {out}")
    return 0


def cmd_coverage(args) -> int:
    panel = build_panel(cache_dir=_cache_dir(args))
    print(coverage_frame(panel).to_string(index=False))
    return 0


def cmd_swr(args) -> int:
    from .tracks.swr import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)))
    print(f"wrote track 2 report to {path}")
    return 0


def cmd_rebalancing(args) -> int:
    from .tracks.rebalancing import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(
        out_dir, build_panel(cache_dir=_cache_dir(args)), step_months=args.step_months
    )
    print(f"wrote track 5 report to {path}")
    return 0


def cmd_dca(args) -> int:
    from .tracks.dca import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)), cache_dir=_cache_dir(args))
    print(f"wrote track 3 report to {path}")
    return 0


def cmd_dip(args) -> int:
    from .tracks.dip import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)), cache_dir=_cache_dir(args))
    print(f"wrote track 7 report to {path}")
    return 0


def cmd_sequence(args) -> int:
    from .tracks.sequence import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)), cache_dir=_cache_dir(args))
    print(f"wrote track 4 report to {path}")
    return 0


def cmd_mortgage(args) -> int:
    from .tracks.mortgage import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)), cache_dir=_cache_dir(args))
    print(f"wrote track 6 report to {path}")
    return 0


def cmd_international(args) -> int:
    from .tracks.international import report

    out_dir = Path(args.out_dir or "reports")
    path = report.write(out_dir, build_panel(cache_dir=_cache_dir(args)), cache_dir=_cache_dir(args))
    print(f"wrote track 8 report to {path}")
    return 0


def cmd_falsify_later(args) -> int:
    from .tracks.falsification import later

    out_dir = Path(args.out_dir or "reports")
    path = later.write(
        out_dir,
        build_panel(cache_dir=_cache_dir(args)),
        replicates=args.replicates,
        cache_dir=_cache_dir(args),
    )
    print(f"wrote track 9 report on tracks 4, 6 and 8 to {path}")
    return 0


def cmd_falsify(args) -> int:
    from .tracks.falsification import analysis

    out_dir = Path(args.out_dir or "reports")
    path = analysis.write(
        out_dir,
        build_panel(cache_dir=_cache_dir(args)),
        replicates=args.replicates,
        cache_dir=_cache_dir(args),
    )
    print(f"wrote track 9 report to {path}")
    return 0


def cmd_attack(args) -> int:
    from .tracks.swr import attack

    out_dir = Path(args.out_dir or "reports")
    path = attack.write(out_dir, build_panel(cache_dir=_cache_dir(args)))
    print(f"wrote headline attack to {path}")
    return 0


def cmd_replicate(args) -> int:
    from .tracks.swr import replicate

    return replicate.main(Path(args.csv), horizon=args.horizon, equity_weight=args.equity_weight)


def cmd_claims(args) -> int:
    from .claims import check

    result = check(Path(args.root or "."))
    print(result.render())
    return 0 if result.ok else 1


def cmd_validate(args) -> int:
    res = run(cache_dir=_cache_dir(args))
    text = render_markdown(res)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"wrote validation report to {args.out}")
    else:
        print(text)
    failed = [c.name for c in res.checks if not c.passed]
    if failed:
        print(f"\nFAILED checks: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="luckycentury", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--cache-dir", default=None, help="where source files are cached")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fetch", help="download source files")
    p.add_argument(
        "keys",
        nargs="*",
        default=[],
        metavar="KEY",
        help=f"source keys to fetch; defaults to all of {', '.join(SOURCES)}",
    )
    p.add_argument("--no-verify", action="store_true")
    p.set_defaults(func=cmd_fetch)

    p = sub.add_parser("build", help="build and save the shared panel")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_build)

    p = sub.add_parser("coverage", help="print per-series coverage")
    p.set_defaults(func=cmd_coverage)

    p = sub.add_parser("swr", help="track 2: safe withdrawal rate stress test")
    p.add_argument("--out-dir", default=None, help="directory for the report and figure")
    p.set_defaults(func=cmd_swr)

    p = sub.add_parser("rebalancing", help="track 5: the rebalancing bonus")
    p.add_argument("--out-dir", default=None, help="directory for the report and figure")
    p.add_argument(
        "--step-months",
        type=int,
        default=1,
        help="subsample start months to run faster; does not change the dependence structure",
    )
    p.set_defaults(func=cmd_rebalancing)

    p = sub.add_parser("dca", help="track 3: dollar-cost averaging versus a lump sum")
    p.add_argument("--out-dir", default=None, help="directory for the report and figure")
    p.set_defaults(func=cmd_dca)

    p = sub.add_parser("dip", help="track 7: buy the dip versus stay the course")
    p.add_argument("--out-dir", default=None, help="directory for the report and figure")
    p.set_defaults(func=cmd_dip)

    for name, helptext, func in (
        ("sequence", "track 4: sequence-of-returns risk", cmd_sequence),
        ("mortgage", "track 6: prepay the mortgage or invest the difference", cmd_mortgage),
        ("international", "track 8: international diversification", cmd_international),
    ):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("--out-dir", default=None, help="directory for the report and figure")
        p.set_defaults(func=func)

    p = sub.add_parser("falsify", help="track 9: attack the results of tracks 2, 3, 5 and 7")
    p.add_argument("--out-dir", default=None, help="directory for the report")
    p.add_argument("--replicates", type=int, default=400, help="bootstrap replicates")
    p.set_defaults(func=cmd_falsify)

    p = sub.add_parser("falsify-later", help="track 9: attack the results of tracks 4, 6 and 8")
    p.add_argument("--out-dir", default=None, help="directory for the report")
    p.add_argument("--replicates", type=int, default=400, help="bootstrap replicates")
    p.set_defaults(func=cmd_falsify_later)

    p = sub.add_parser("attack", help="sweep every analyst choice behind the headline")
    p.add_argument("--out-dir", default=None)
    p.set_defaults(func=cmd_attack)

    p = sub.add_parser(
        "replicate", help="test the headline on your own annual return data (one CSV)"
    )
    p.add_argument("csv", help="columns: country, year, equity_real, bond_real")
    p.add_argument("--horizon", type=int, default=30)
    p.add_argument("--equity-weight", type=float, default=0.60)
    p.set_defaults(func=cmd_replicate)

    p = sub.add_parser(
        "claims", help="check published claims for retracted phrasing and drift"
    )
    p.add_argument("--root", default=None, help="repository root to scan")
    p.set_defaults(func=cmd_claims)

    p = sub.add_parser("validate", help="run the validation report")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_validate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
