"""Command line: coveragegaps coverage.csv."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from typing import List, Optional

from . import __version__
from .analyze import ERROR, WARNING, CoverageError, build_report, parse_date, read_rows
from .render import build_html, render_csv, render_json, render_text

FAIL_LEVELS = ("never", "error", "warning")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="coveragegaps",
        description="Find the gaps and overlaps in a patient's coverage timeline, and whether the date of service fell in one.",
    )
    parser.add_argument("coverage", help="CSV with patient_id, payer and start_date (end_date, product, member_id, dos optional)")
    parser.add_argument("--as-of", dest="as_of", help="Date to treat open spans as running to, YYYY-MM-DD (default: today)")
    parser.add_argument("--format", choices=("text", "json", "csv"), default="text", help="Output format (default: text)")
    parser.add_argument("--html", dest="html_path", help="Also write a single-file HTML dashboard here")
    parser.add_argument("--fail-on", choices=FAIL_LEVELS, default="error",
                        help="Exit 1 at this level of finding (default: error)")
    parser.add_argument("--quiet", action="store_true", help="Print nothing on stdout (use with --html)")
    parser.add_argument("--version", action="version", version=f"coveragegaps {__version__}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        as_of = parse_date(args.as_of) if args.as_of else dt.date.today()
    except ValueError:
        parser.error(f"--as-of is not a date: {args.as_of!r}")

    try:
        rows = read_rows(args.coverage)
    except (OSError, CoverageError) as exc:
        print(f"coveragegaps: {exc}", file=sys.stderr)
        return 2

    report = build_report(rows, as_of=as_of)

    if not args.quiet:
        if args.format == "json":
            print(render_json(report))
        elif args.format == "csv":
            sys.stdout.write(render_csv(report))
        else:
            print(render_text(report))

    if args.html_path:
        with open(args.html_path, "w", encoding="utf-8") as handle:
            handle.write(build_html(report, source=args.coverage))
        if not args.quiet:
            print(f"\nwrote {args.html_path}", file=sys.stderr)

    for problem in report.problems:
        print(f"coveragegaps: skipped row - {problem}", file=sys.stderr)

    if args.fail_on in (ERROR, WARNING) and report.with_findings(ERROR):
        print(f"coveragegaps: {len(report.with_findings(ERROR))} patient(s) with errors", file=sys.stderr)
        return 1
    if args.fail_on == WARNING and report.with_findings(WARNING):
        print(f"coveragegaps: {len(report.with_findings(WARNING))} patient(s) with warnings", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
