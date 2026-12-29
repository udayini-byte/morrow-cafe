"""Command line: python -m mergeguard analyze REPO --base main --target feature/x"""
from __future__ import annotations

import argparse
import sys

from . import MergeGuardError
from .engine import analyze
from .findings import SEVERITIES
from .report import write_reports


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(prog="mergeguard")
    sub = cli.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("analyze", help="compare two branches")
    cmd.add_argument("repository")
    cmd.add_argument("--base", default="main")
    cmd.add_argument("--target", required=True)
    cmd.add_argument("--output", default="mergeguard-report")
    cmd.add_argument("--parser", default="auto", choices=["auto", "nikic", "tokenizer"])
    cmd.add_argument("--no-phpstan", action="store_true")
    cmd.add_argument("--fail-on", choices=SEVERITIES,
                     help="exit 1 if a finding is at least this severe (for CI)")
    args = cli.parse_args(argv)
    try:
        report = analyze(args.repository, args.base, args.target, args.parser, not args.no_phpstan)
        json_path, md_path = write_reports(report, args.output)
    except MergeGuardError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    s = report["summary"]
    print(f"{s['total']} finding(s): {s['confirmed_errors']} confirmed, {s['potential_risks']} potential")
    for f in report["findings"]:
        print(f"  [{f['severity']:8}] {f['rule_id']} {f['affected']['file']}:{f['affected']['line']}  {f['title']}")
    for warning in report["warnings"]:
        print(f"warning: {warning}", file=sys.stderr)
    print(f"Reports: {md_path}  {json_path}")
    if args.fail_on:
        limit = SEVERITIES.index(args.fail_on)
        if any(SEVERITIES.index(f["severity"]) <= limit for f in report["findings"]):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
