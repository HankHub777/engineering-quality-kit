"""Small helpers: filesystem walk, git queries, tool lookup, redaction."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

# Directories never scanned: VCS, environments, caches, eqk's own output.
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".quality",
    "dist",
    "build",
    ".mypy_cache",
    ".ruff_cache",
    ".pytest_cache",
    ".tox",
    ".next",
}
MAX_FILES = 50_000


class UsageError(RuntimeError):
    """A usage or state error the user can fix; the CLI exits 4. Anything else is an eqk bug (exit 5)."""


def walk_files(root: Path) -> list[str]:
    """Relative POSIX paths of files under root, skipping SKIP_DIRS and hidden dirs (except .github)."""
    out: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and (not d.startswith(".") or d == ".github"))
        for name in filenames:
            out.append(Path(dirpath, name).relative_to(root).as_posix())
            if len(out) >= MAX_FILES:
                return out
    return out


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_in(name: str, dirs: list[str]) -> str | None:
    """Absolute path of program `name` in one of `dirs`, and nowhere else.

    eqk is run inside repositories it does not trust. shutil.which (even with path=) and
    CreateProcess on Windows look in the current directory first, and an empty PATH entry means
    the current directory on POSIX: a repo could plant its own `git`. So: no bare names, and
    the current directory counts only if it is literally listed.
    """
    names = [name]
    if sys.platform == "win32":
        exts = [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
        names = [name + e for e in exts]
        if name.lower().endswith(tuple(e.lower() for e in exts)):
            names.insert(0, name)
    for d in dirs:
        for n in names if d else ():
            full = os.path.abspath(os.path.join(d, n))
            if os.path.isfile(full) and os.access(full, os.X_OK):
                return full
    return None


def _path_dirs() -> list[str]:
    default = "" if sys.platform == "win32" else os.defpath  # the Windows default contains "."
    return os.environ.get("PATH", default).split(os.pathsep)


@lru_cache(maxsize=1)
def _git_exe() -> str | None:
    return _find_in("git", _path_dirs())


def git(root: Path, *args: str) -> tuple[int, str]:
    exe = _git_exe()
    if exe is None:
        return 127, ""
    try:
        p = subprocess.run(
            [exe, "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""
    return p.returncode, p.stdout.strip()


def git_state(root: Path) -> dict:
    code, inside = git(root, "rev-parse", "--is-inside-work-tree")
    if code != 0 or inside != "true":
        return {"is_repo": False, "commit": None, "dirty": None}
    code, head = git(root, "rev-parse", "HEAD")
    _, status = git(root, "status", "--porcelain")
    return {"is_repo": True, "commit": head if code == 0 else None, "dirty": bool(status)}


def project_id(root: Path) -> str:
    """Stable, non-identifying id: hash of the root commit, else of the directory name."""
    code, roots = git(root, "rev-list", "--max-parents=0", "HEAD")
    seed = roots.splitlines()[0] if code == 0 and roots else "dir:" + root.resolve().name
    return "proj-" + hashlib.sha256(seed.encode()).hexdigest()[:12]


_REPO_TOOL_DIRS = (
    (".venv/bin", "repo-venv"),
    (".venv/Scripts", "repo-venv"),
    ("venv/bin", "repo-venv"),
    ("venv/Scripts", "repo-venv"),
    ("node_modules/.bin", "repo-node_modules"),
)


def resolve_tool(name: str, root: Path) -> tuple[str | None, str | None]:
    """Find a tool: repo-local environments first, then PATH. Never installs anything."""
    for sub, label in _REPO_TOOL_DIRS:
        found = _find_in(name, [str(root / sub)])
        if found:
            return found, label
    found = _find_in(name, _path_dirs())
    return (found, "PATH") if found else (None, None)


_SECRET_RE = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|token|secret|passw(?:or)?d|authorization)"
    r"([ \t]*[:=][ \t]*|[ \t]+)"  # separator stays on one line
    r"((?:bearer|basic)[ \t]+\S+|\S+)"  # value, including an auth scheme prefix
)
_TOKEN_SHAPES = re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})\b")


def redact(text: str, root: Path) -> str:
    """Strip local paths and obvious credentials before anything is written to a report."""
    for p in {str(root), str(root.resolve())}:
        text = text.replace(p, "<repo>")
    home = str(Path.home())
    if home and home != "/":
        text = text.replace(home, "~")
    text = _SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}<redacted>", text)
    return _TOKEN_SHAPES.sub("<redacted>", text)
