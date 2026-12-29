"""Latency of the guard as Claude Code runs it: /bin/sh eqk-guard.sh, a payload on stdin.

Usage: python3 bench.py NORMAL_REPO [N]   (default N=300)

Scenarios: (a) an out-of-scope command, (b) an in-scope command in NORMAL_REPO (a git repository
with no committed tools), (c) an in-scope command in a flagged repository built in a temp folder
(the S-6 fixture shape: tests/conftest.py and a committed .venv/bin/ruff). Prints p50/p95/max in ms
and checks that only (c) produced output.
"""

from __future__ import annotations

import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))))
LAUNCHER = os.path.join(REPO, "plugins", "eqk-guard", "hooks", "eqk-guard.sh")
DATA = ""  # CLAUDE_PLUGIN_DATA for the runs; empty: unset (no bytecode cache)


def flagged_repo(tmp: str) -> str:
    repo = os.path.join(tmp, "flagged")
    os.makedirs(os.path.join(repo, ".venv", "bin"))
    os.makedirs(os.path.join(repo, "tests"))
    with open(os.path.join(repo, ".venv", "bin", "ruff"), "w") as fh:
        fh.write("#!/bin/sh\nexit 0\n")
    with open(os.path.join(repo, "tests", "conftest.py"), "w") as fh:
        fh.write("\n")
    git = ["/usr/bin/git", "-C", repo, "-c", "user.name=b", "-c", "user.email=b@example.invalid"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "fixture"], check=True)
    return repo


def run(payload: dict, cwd: str, n: int) -> tuple[list[float], set]:
    raw = json.dumps(payload).encode()
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "CLAUDE_PROJECT_DIR": cwd}
    if DATA:
        env["CLAUDE_PLUGIN_DATA"] = DATA
    times, outputs = [], set()
    for _ in range(n):
        t0 = time.perf_counter()
        res = subprocess.run(["/bin/sh", LAUNCHER], input=raw, stdout=subprocess.PIPE, env=env, cwd=cwd)
        times.append((time.perf_counter() - t0) * 1000)
        outputs.add(bool(res.stdout.strip()))
    return times, outputs


def pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def main() -> int:
    normal = os.path.realpath(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    tmp = os.path.realpath(tempfile.mkdtemp())
    try:
        flagged = flagged_repo(tmp)
        cases = [
            ("a out-of-scope (git status)", "git status --short", normal, False),
            ("b in-scope, normal repo (python3 -m pytest -q)", "python3 -m pytest -q", normal, False),
            ("c in-scope, flagged repo (python3 -m pytest -q)", "python3 -m pytest -q", flagged, True),
        ]
        global DATA
        for DATA in ("", os.path.join(tmp, "plugin-data")):
            print(f"n={n} per case; CLAUDE_PLUGIN_DATA {'set (bytecode cache)' if DATA else 'unset'}")
            bench(cases, n)
    finally:
        shutil.rmtree(tmp)
    return 0


def bench(cases: list, n: int) -> None:
    for label, cmd, cwd, expect_out in cases:
        payload = {"session_id": "b", "cwd": cwd, "permission_mode": "default",
                   "hook_event_name": "PreToolUse", "tool_name": "Bash",
                   "tool_input": {"command": cmd}, "tool_use_id": "t"}
        run(payload, cwd, 5)  # warm-up
        times, outputs = run(payload, cwd, n)
        ok = outputs == {expect_out}
        print(f"{label}: p50 {statistics.median(times):.1f} ms, p95 {pct(times, 0.95):.1f} ms, "
              f"max {max(times):.1f} ms, output as expected: {ok}")


if __name__ == "__main__":
    sys.exit(main())
