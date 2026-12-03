"""Reproduce the PoC evidence in docs/poc-evidence/ (or in the folder given as argument).

Requires ruff, pytest, mypy, tsc, npm and markdownlint-cli2 on PATH; missing tools make the
matching tests skip, which is recorded. Standard library only; runs on macOS and Windows.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(KIT), "PYTHONIOENCODING": "utf-8"}
TOOLS = ("git", "ruff", "pytest", "mypy", "tsc", "node", "npm", "markdownlint-cli2")


def run(*cmd: str, cwd: Path = KIT, env: dict[str, str] = ENV, stderr: int = subprocess.STDOUT) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=stderr, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def git(root: Path, *args: str) -> str:
    identity = ("-c", "user.name=poc", "-c", "user.email=poc@example.invalid", "-c", "maintenance.auto=false")
    code, out = run("git", "-C", str(root), *identity, *args)
    if code != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{out}")
    return out


def environment() -> str:
    lines = ["# environment", f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}", f"{platform.system()} {platform.machine()}"]
    lines.append(f"Python {platform.python_version()}")
    for tool in TOOLS:
        exe = shutil.which(tool)  # npm is npm.cmd on Windows
        version = run(exe, "--version")[1].splitlines()[:1] if exe else []
        lines.append(f"{tool:18} {version[0] if version else 'MISSING'}")
    return "\n".join(lines) + "\n"


def sample_reports(out: Path, tmp: Path) -> None:
    """Pass, incomplete (skipped), incomplete (no tools), fail (injected defect), revert."""
    repo = tmp / "repo"
    shutil.copytree(KIT / "examples/python-existing", repo, ignore=shutil.ignore_patterns("__pycache__", ".*_cache"))
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "init")

    def eqk(*args: str, env: dict[str, str] = ENV) -> str:
        code, text = run(sys.executable, "-P", "-m", "eqk", *args, str(repo), env=env, stderr=subprocess.DEVNULL)
        return f"{text}exit={code}\n"

    def record(name: str, *args: str, env: dict[str, str] = ENV) -> None:
        write(out / f"{name}.txt", eqk("verify", *args, env=env))
        write(out / f"{name}.json", (repo / ".quality/reports/latest.json").read_text(encoding="utf-8"))

    eqk("apply", "--profile", "python-data", "--yes")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "adopt eqk")
    record("01-pass")
    record("02-incomplete-skipped", "--skip", "py.test")
    bare_path = "/usr/bin:/bin"  # git, but none of the tools
    if sys.platform == "win32":
        bare_path = os.pathsep.join(
            [os.path.join(os.environ["SystemRoot"], "System32"), os.path.dirname(shutil.which("git") or "")]
        )
    record("03-incomplete-unavailable", env={**ENV, "PATH": bare_path})
    stock = repo / "inventory/stock.py"
    write(stock, "import os\n" + stock.read_text(encoding="utf-8"))
    record("04-fail-injected-defect")

    git(repo, "reset", "-q", "--hard", "HEAD~1")  # back to the pre-adoption commit
    git(repo, "clean", "-qfdx")  # ignored run outputs too, or apply would record them as pre-existing (A-2)
    eqk("apply", "--profile", "python-data", "--yes")
    eqk("verify")
    text = eqk("revert") + git(repo, "status", "--porcelain", "--ignored")
    write(out / "05-revert.txt", text + "(empty status above = tree restored)\n")


def self_check(tmp: Path) -> str:
    """The kit verifies itself, from a clone with the tracked working files on top.

    Not in KIT itself: the check covers the whole folder, and untracked local notes would end up in
    the evidence. PYTHONPATH is unset so it cannot pass only because of this script.
    """
    kit = tmp / "kit"
    git(KIT, "clone", "-q", "--no-hardlinks", str(KIT), str(kit))
    for name in git(KIT, "ls-files", "-z").split("\0"):
        if name and (KIT / name).is_file():
            (kit / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(KIT / name, kit / name)
    env = {k: v for k, v in ENV.items() if k != "PYTHONPATH"}
    cmd = (sys.executable, "-m", "eqk", "verify", "--profile", "python-data", "--out", str(tmp / "self"), ".")
    code, text = run(*cmd, cwd=kit, env=env, stderr=subprocess.DEVNULL)
    return f"{text}exit={code}\n"


def main() -> None:
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else KIT / "docs/poc-evidence"
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        tmp = Path(d).resolve()
        check = self_check(tmp)  # first: nothing in KIT has been rewritten yet
        write(out / "environment.txt", environment())
        code, text = run(sys.executable, "-m", "unittest", "-v", "tests.test_unit", "tests.test_acceptance")
        write(out / "test-run.txt", f"{text}unittest exit={code}\n")
        sample_reports(out, tmp)
        write(out / "06-self-check.txt", check)
    print(f"evidence written to {out}")


if __name__ == "__main__":
    main()
