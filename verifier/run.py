#!/usr/bin/env python3
"""Run the TicketKit black-box verifier (Python 3.13, stdlib only)."""
from __future__ import annotations

import argparse
import json
import platform
import sqlite3
import subprocess
import sys
from pathlib import Path

import cases_desktop  # noqa: F401
import cases_mobile  # noqa: F401
import cases_web  # noqa: F401
import cases_version_cache  # noqa: F401
import cases_regression  # noqa: F401
from harness import TESTS, Harness, find_go, run_all


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    default_candidate = Path(__file__).resolve().parent.parent / "multiclient"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", default=str(default_candidate), help="candidate multiclient root")
    parser.add_argument("--go", dest="go_bin", help="path to go; defaults to GO_BIN or PATH")
    parser.add_argument("--filter", action="append", help="run tests whose id contains this token")
    parser.add_argument("--json-out", help="write machine-readable summary to this path")
    parser.add_argument("--list", action="store_true", help="list registered test ids")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list:
        for test in TESTS:
            print(f"{test.id}\t{test.group}\t{test.title}")
        return 0
    candidate_arg = Path(args.candidate)
    candidate = candidate_arg.resolve()
    package_root = Path(__file__).resolve().parent.parent
    try:
        display_candidate = candidate.relative_to(package_root).as_posix()
    except ValueError:
        display_candidate = candidate_arg.as_posix()
    try:
        go_bin = args.go_bin or find_go()
        go_version = subprocess.run(
            [go_bin, "version"], capture_output=True, text=True, encoding="utf-8", errors="replace"
        ).stdout.strip()
        print(f"candidate={display_candidate}", flush=True)
        print(f"go={go_version}", flush=True)
        print(f"python={sys.version.split()[0]} sqlite3={sqlite3.sqlite_version} platform={platform.platform()}", flush=True)
        harness = Harness(candidate, go_bin)
        try:
            exit_code, summary = run_all(harness, selected=args.filter)
        finally:
            harness.close()
    except Exception as exc:
        print(f"VERIFIER_ERROR {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 2
    summary["candidate"] = display_candidate
    summary["versions"] = {
        "go": go_version,
        "python": sys.version.split()[0],
        "sqlite3": sqlite3.sqlite_version,
        "platform": platform.platform(),
    }
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"json_out={output}", flush=True)
    print("RESULT_BEGIN", flush=True)
    print(f"passed={summary['passed']} failed={summary['failed']} total_run={summary['total_run']}")
    for item in summary["tests"]:
        print(f"{item['id']} {item['status']}  {item['title']}")
    print("RESULT_END", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
