"""Summarize eqk-guard's log: how often it asked, in which repositories, and when it failed.

Usage: python3 usage.py [--log FILE] [--days N]     (Python 3.9+, stdlib only, reads one file)

The log is written by the hook on this machine and sent nowhere. It holds repository paths and
command kinds, never the commands.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

PLUGIN_ID = "eqk-guard-engineering-quality-kit"  # Claude Code's folder name for eqk-guard@engineering-quality-kit
LINE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ) eqk-guard( launcher)?: (.*)$")
CHECKED = re.compile(r"^(ask|silent) repo=(.*) kinds=\S*$")


def default_log() -> str:
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(config, "plugins", "data", PLUGIN_ID, "eqk-guard.log")


def summarize(lines: list[str], since: datetime | None = None) -> dict:
    asks: Counter = Counter()
    silent: Counter = Counter()
    failures: Counter = Counter()
    days = set()
    unreadable = unread = unread_asks = 0
    for line in lines:
        m = LINE.match(line.rstrip("\n"))
        if not m:
            unread += bool(line.strip())
            continue
        when = datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if since is not None and when < since:
            continue
        days.add(m.group(1)[:10])
        checked = None if m.group(2) else CHECKED.match(m.group(3))
        if checked:
            unread_asks += line.rstrip().endswith("kinds=unreadable")
            (asks if checked.group(1) == "ask" else silent)[checked.group(2)] += 1
        elif m.group(3).startswith("unreadable command"):  # if it mattered, an ask line follows
            unreadable += 1
        elif not m.group(3).startswith("dropped PATH entry"):  # that one still checks the command
            failures[m.group(3)] += 1
    return {
        "days": sorted(days), "asks": asks, "silent": silent, "failures": failures,
        "unreadable": unreadable, "unreadable_asks": unread_asks, "unread": unread,
    }


def render(s: dict) -> str:
    asks, silent, failures = sum(s["asks"].values()), sum(s["silent"].values()), sum(s["failures"].values())
    if not s["days"]:
        return "No guard activity in this period."
    out = [
        f"Days with activity: {len(s['days'])} ({s['days'][0]} to {s['days'][-1]}, UTC)",
        f"Commands checked: {asks + silent} in {len(set(s['asks']) | set(s['silent']))} repositories",
        f"  no question: {silent}",
        f"  asked:       {asks}",
        f"Not checked because the guard failed: {failures}",
        f"Commands it could not split into words: {s['unreadable']}, of which it asked about {s['unreadable_asks']}",
    ]
    if s["asks"]:
        out += ["", "Repositories where it asked. One you trust and work in is an unnecessary question:"]
        out += [f"  {n:4}  {repo}" for repo, n in s["asks"].most_common()]
    if s["failures"]:
        out += ["", "Failures:"] + [f"  {n:4}  {why}" for why, n in s["failures"].most_common(10)]
    if s["unread"]:
        out += ["", f"Lines not understood: {s['unread']}"]
    return "\n".join(out)


def _days(text: str) -> int:
    n = int(text)
    if not 1 <= n <= 3650:
        raise argparse.ArgumentTypeError("must be from 1 to 3650")
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Summarize eqk-guard's log.")
    ap.add_argument("--log", default=default_log(), help="log file (default: the installed plugin's)")
    ap.add_argument("--days", type=_days, help="only the last N days")
    args = ap.parse_args(argv)
    try:
        with open(args.log, encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        print(f"No log at {args.log}: the guard is not installed, or has checked nothing yet.", file=sys.stderr)
        return 1
    since = datetime.now(timezone.utc) - timedelta(days=args.days) if args.days else None
    print(render(summarize(lines, since)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
