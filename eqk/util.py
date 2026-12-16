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


# The repository being looked at is not trusted, and git runs commands that its own files name.
# Filter drivers have arbitrary names, so _dirty() turns those off separately.
_GIT_SAFE = (
    *("-c", "core.fsmonitor=false"),  # a command run by `git status`
    *("-c", "core.hooksPath=/dev/null"),
    *("-c", "safe.bareRepository=explicit"),  # tracked files that form a repository (survives git clone)
)
_GIT_SAFE_ENV = {
    "GIT_OPTIONAL_LOCKS": "0",  # git status must not rewrite the index: eqk inspect is read-only
    "GIT_NO_LAZY_FETCH": "1",  # a partial clone fetches missing objects with a configurable command
    "GIT_ALLOW_PROTOCOL": "none",  # the same for git older than 2.45
}


def git(root: Path, *args: str, config: dict[str, str] | None = None) -> tuple[int, str]:
    """Run git without letting the repository run anything. `config` holds extra overrides."""
    exe = _git_exe()
    if exe is None:
        return 127, ""
    env = {**os.environ, **_GIT_SAFE_ENV}
    if config:  # not -c: a filter name may contain "="
        n = int(env.get("GIT_CONFIG_COUNT") or 0)
        for key, value in config.items():
            env[f"GIT_CONFIG_KEY_{n}"], env[f"GIT_CONFIG_VALUE_{n}"] = key, value
            n += 1
        env["GIT_CONFIG_COUNT"] = str(n)
    try:
        p = subprocess.run(
            [exe, *_GIT_SAFE, "-C", str(root), *args],
            capture_output=True,
            encoding="utf-8",
            errors="surrogateescape",
            timeout=30,
            env=env,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""
    return p.returncode, p.stdout.strip()


def _dirty(top: Path) -> bool:
    """Is the work tree at `top` changed? If git cannot tell, the answer is yes."""
    code, listing = git(top, "config", "--list", "--show-scope", "--name-only", "-z")
    if code != 0:
        return True
    fields = listing.split("\0")
    off: dict[str, str] = {}
    for scope, key in zip(fields[::2], fields[1::2], strict=False):
        # Only drivers the repository defines; the user's own (e.g. a global git-lfs) keep working.
        if scope in ("local", "worktree") and key.startswith("filter."):
            driver = key.rpartition(".")[0]
            off |= {f"{driver}.clean": "", f"{driver}.process": "", f"{driver}.required": "false"}
    # Submodules have their own config, so they are checked one by one below, not by this call.
    code, status = git(top, "status", "--porcelain", "--ignore-submodules=dirty", config=off)
    if code != 0 or status:
        return True
    code, index = git(top, "ls-files", "--stage", "-z")
    if code != 0:
        return True
    links = [top / entry.split("\t", 1)[1] for entry in index.split("\0") if entry.startswith("160000 ")]
    return any(_dirty(sub) for sub in links if (sub / ".git").exists())


def git_state(root: Path) -> dict:
    code, inside = git(root, "rev-parse", "--is-inside-work-tree")
    if code != 0 or inside != "true":
        return {"is_repo": False, "commit": None, "dirty": None}
    code, head = git(root, "rev-parse", "HEAD")
    top_code, top = git(root, "rev-parse", "--show-toplevel")
    return {"is_repo": True, "commit": head if code == 0 else None, "dirty": top_code != 0 or _dirty(Path(top))}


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


def repo_tool_path(name: str, root: Path) -> str | None:
    """The tool in the repository's own environments (.venv, venv, node_modules), if any."""
    for sub, _ in _REPO_TOOL_DIRS:
        found = _find_in(name, [str(root / sub)])
        if found:
            return found
    return None


def tool_path_dirs(root: Path, repo_tools: bool = True) -> list[str]:
    """The PATH entries tools are looked up in, and that the tools themselves get.

    Without repo_tools, entries inside the repository (an activated .venv, node_modules/.bin) are
    dropped (E-2), and so are relative ones: the tools run in the repository.
    """
    dirs = _path_dirs()
    if repo_tools:
        return dirs
    inside = root.resolve()
    kept = []
    for d in dirs:
        if not d or not os.path.isabs(d):
            continue
        real = Path(os.path.realpath(d))
        if not real.is_relative_to(inside):
            kept.append(d)
    return kept


def resolve_tool(name: str, root: Path, repo_tools: bool = True) -> tuple[str | None, str | None]:
    """Find a tool: repo-local environments first, then PATH; without repo_tools, PATH outside the repo.

    Never installs anything.
    """
    for sub, label in _REPO_TOOL_DIRS if repo_tools else ():
        found = _find_in(name, [str(root / sub)])
        if found:
            return found, label
    found = _find_in(name, tool_path_dirs(root, repo_tools))
    return (found, "PATH") if found else (None, None)


_SECRET_RE = re.compile(
    r"(?i)\b(api[_-]?key|access[_-]?token|token|secret|passw(?:or)?d|authorization)"
    r"([ \t]*[:=][ \t]*|[ \t]+)"  # separator stays on one line
    r"((?:bearer|basic)[ \t]+\S+|\S+)"  # value, including an auth scheme prefix
)
_TOKEN_SHAPES = re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})\b")


def _path_re(path: str, windows: bool) -> re.Pattern[str]:
    """Match `path` as tools print it. Windows paths are case-insensitive and appear with either
    separator, doubled inside Python string literals."""
    if not windows:
        return re.compile(re.escape(path))
    return re.compile(r"[\\/]+".join(re.escape(part) for part in re.split(r"[\\/]+", path)), re.IGNORECASE)


def redact(text: str, root: Path) -> str:
    """Strip local paths and obvious credentials before anything is written to a report."""
    windows = sys.platform == "win32"
    for p in {str(root), str(root.resolve())}:
        text = _path_re(p, windows).sub("<repo>", text)
    home = str(Path.home())
    if home and home != "/":
        text = _path_re(home, windows).sub("~", text)
    text = _SECRET_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}<redacted>", text)
    return _TOKEN_SHAPES.sub("<redacted>", text)
