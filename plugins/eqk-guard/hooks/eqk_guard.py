"""eqk guard: a Claude Code PreToolUse hook for the Bash tool (issue S-6).

It answers "ask" only when both hold:
  (a) the command runs something from the quality-check family that executes repository code
      (see classify_segment), or an executable inside the repository's .venv, venv or
      node_modules/.bin; and
  (b) the repository brings its own tools, as eqk's inspect and verify see it: it commits tool
      executables (strong_signal: `git ls-files` lists files under .venv/bin, .venv/Scripts,
      venv/bin, venv/Scripts or node_modules/.bin), or a tool there is "suspect" (suspect_tools:
      a "ruff" or "vale" that is a script, or a command the project itself declares).
Otherwise it prints nothing, and Claude Code's normal permission flow applies.

It fails open: after any exception, timeout or malformed input it exits 0 with no decision, and adds
one line to $CLAUDE_PLUGIN_DATA/eqk-guard.log when that is set. If the command looked like one it
should have checked, it also tells the user, with a "systemMessage" (notice). It never answers "deny"
or "allow".

Run it only through eqk-guard.sh (fixed PATH, trusted python3, -I -S). Python 3.9+, stdlib only.
It never imports or executes anything from the repository; git runs from fixed system folders with
global and system config ignored and the same overrides as eqk's own git calls (G-5):
core.fsmonitor and core.hooksPath off, safe.bareRepository=explicit, no lazy fetch.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import stat
import sys
import time

FIXED_PATH = ("/usr/bin", "/bin", "/usr/sbin", "/sbin", "/opt/homebrew/bin", "/usr/local/bin")
WATCHDOG_SECONDS = 5
GIT_TIMEOUT = 3
MAX_MANIFEST = 1_000_000
FOLD = sys.platform in ("darwin", "win32")  # case-insensitive file systems

# --- command classification -------------------------------------------------------------------

PY_MODULES = {"pytest": "tests", "unittest": "tests", "mypy": "mypy", "tox": "tests", "nox": "tests"}
DIRECT = {
    "pytest": "tests", "py.test": "tests", "tox": "tests", "nox": "tests",
    "mypy": "mypy", "eslint": "eslint", "markdownlint-cli2": "markdownlint",
    "jest": "tests", "vitest": "tests", "mocha": "tests",
    "npx": "npx", "bunx": "npx",
}
NPM_SCRIPT = {"test", "t", "tst", "run", "run-script", "rum", "urn", "exec", "x", "it", "install-test", "cit"}
# yarn/pnpm/bun: run|test|exec, and "yarn <script>" shorthand (anything that is not a built-in).
PKG_BUILTINS = {
    "add", "audit", "autoclean", "bin", "cache", "check", "config", "create", "dedupe", "dlx",
    "fetch", "global", "help", "import", "info", "init", "install", "i", "licenses", "link", "list",
    "ls", "login", "logout", "outdated", "owner", "pack", "patch", "patch-commit", "plugin",
    "policies", "prune", "publish", "rebuild", "remove", "rm", "root", "set", "setup", "store",
    "tag", "team", "unlink", "unplug", "up", "update", "upgrade", "upgrade-interactive", "version",
    "versions", "why", "workspaces", "server", "env", "--version", "-v", "--help", "-h",
}
PKG_SCRIPT = {"run", "test", "t", "exec", "x"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
# Wrappers whose remaining words are another command. Value: options that take an argument.
WRAPPERS = {
    "command": set(), "exec": {"-a"}, "builtin": set(), "nohup": set(), "time": {"-o", "-f"},
    "nice": {"-n"}, "timeout": {"-s", "-k", "--signal", "--kill-after"}, "xargs": {
        "-I", "-i", "-n", "-L", "-l", "-P", "-s", "-d", "-E", "-e", "-a", "--max-args", "--max-procs",
        "--arg-file", "--delimiter", "--replace",
    },
}
RUNNERS = {  # "<tool> run <command...>"
    "uv": {"--with", "--python", "-p", "--project", "--directory", "--group", "--extra", "--env-file",
           "--with-requirements", "--package", "--index", "--index-url", "--extra-index-url"},
    "poetry": {"-C", "--directory", "-P", "--project"},
    "pdm": {"-p", "--project"},
    "pipenv": set(),
    "hatch": {"-e", "--env"},
    "rye": set(),
}
TOOL_DIRS = ((".venv",), ("venv",), ("node_modules", ".bin"))
NATIVE_TOOLS = ("ruff", "vale")  # compiled programs: a script under one of these names is another program
SCRIPT_SUFFIXES = (".cmd", ".bat", ".ps1", ".sh", ".py")
TOOL_BIN = ((".venv", "bin"), (".venv", "Scripts"), ("venv", "bin"), ("venv", "Scripts"), ("node_modules", ".bin"))

# Words that make a command worth a notice when it could not be checked. Broader than the
# classification on purpose. The launcher has the same list as shell patterns (a test compares them).
MENTIONS = (
    "pytest", "py.test", "unittest", "tox", "nox", "mypy", "eslint", "markdownlint", "jest", "vitest",
    "mocha", "npx", "npm", "yarn", "bunx", "bun run", "bun test", "bun exec", "bun x", "bun -", "eqk", "venv", "node_modules",
)
CD_RE = re.compile(r"""\b(?:cd|pushd)\s+(?:"([^"\n]+)"|'([^'\n]+)'|([^\s;&|()<>]+))""")  # for unreadable()
MENTION_RE = re.compile("|".join(re.escape(w) for w in MENTIONS), re.IGNORECASE)

SEP_CHARS = set(";&|()\n")
REDIR_CHARS = set("<>")
ASSIGN_START = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_")
ASSIGN_REST = ASSIGN_START | set("0123456789")


def _norm(s: str) -> str:
    return s.casefold() if FOLD else s


TOOL_DIRS_N = tuple(tuple(_norm(x) for x in t) for t in TOOL_DIRS)
TOOL_BIN_N = tuple(tuple(_norm(x) for x in t) for t in TOOL_BIN)


def split_segments(command: str) -> list[list[str]]:
    """Split a shell command into simple commands (lists of words).

    Separators: && || ; | & newline ( ) . Redirections (<, >, >>, 2>&1, <<EOF) and their targets are
    dropped. Quotes are respected. Raises ValueError on unbalanced quotes.
    """
    command = command.replace("\\\n", " ")
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|()<>\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    segments: list[list[str]] = []
    cur: list[str] = []
    skip_next = False
    for tok in lex:
        # A quoted ";" or "|" comes out of shlex like an operator and splits too: that can only
        # add segments (more matches), never hide a command.
        if tok and set(tok) <= (SEP_CHARS | REDIR_CHARS):
            if set(tok) & REDIR_CHARS:
                skip_next = True  # the next word is the redirection target (or heredoc tag)
                if cur and cur[-1].isdigit():
                    cur.pop()  # "2>&1": the fd number is not an argument
                if set(tok) & {";", "|", "(", ")", "\n"}:  # an operator glued to it (rare)
                    segments.append(cur)
                    cur = []
                continue
            segments.append(cur)
            cur = []
            skip_next = False
            continue
        if skip_next:
            skip_next = False
            continue
        cur.append(tok)
    segments.append(cur)
    return [s for s in segments if s]


def _is_assignment(word: str) -> bool:
    name, eq, _ = word.partition("=")
    return bool(eq) and bool(name) and name[0] in ASSIGN_START and set(name) <= ASSIGN_REST


def _skip_options(words: list[str], i: int, with_arg: set) -> int:
    """Skip options starting at words[i]; return the index of the first non-option word."""
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        if words[i] == "--":
            return i + 1
        opt = words[i].split("=", 1)[0]
        i += 2 if (opt in with_arg and "=" not in words[i]) else 1
    return i


def _python_module(words: list[str]) -> str | None:
    """`python* [flags] -m MODULE ...` -> MODULE; None for -c, a script, or no -m."""
    i = 1
    while i < len(words):
        w = words[i]
        if w == "--" or not w.startswith("-") or w == "-":
            return None  # a script path, stdin, or end of options
        if w.startswith("--"):
            i += 1
            continue
        flags = w[1:]
        for j, ch in enumerate(flags):
            if ch == "m":
                rest = flags[j + 1:]
                if rest:
                    return rest
                return words[i + 1] if i + 1 < len(words) else None
            if ch == "c":
                return None
            if ch in "XW":
                if not flags[j + 1:]:
                    i += 1  # value is the next word
                break
        i += 1
    return None


def _is_python(name: str) -> bool:
    n = _norm(name)
    if n.endswith(".exe"):
        n = n[:-4]
    if not n.startswith("python"):
        return False
    tail = n[len("python"):]
    return tail == "" or all(c in "0123456789." for c in tail) or tail in ("3-dbg", "w")


def _eqk_kind(args: list[str]) -> str | None:
    """eqk with a verify that opts out of eqk's own block."""
    if "verify" not in args:
        return None
    for a in args:
        if a in ("--use-repo-tools", "--no-repo-tools"):
            return "eqk:" + a
    return None


class Hit:
    """One segment in scope: what it runs, and where."""

    def __init__(self, kind: str, label: str, cwd: str, path: str | None = None):
        self.kind = kind      # tests, mypy, eslint, markdownlint, script, npx, repo-exe, eqk:<flag>
        self.label = label    # short text naming the command
        self.cwd = cwd        # the folder it runs in (after a leading cd)
        self.path = path      # repo-exe: the absolute path of the executable

    def __repr__(self) -> str:  # for test failure messages
        return f"Hit({self.kind!r}, {self.label!r})"


def _under_tool_dir(path: str) -> bool:
    """Does an absolute path have .venv/, venv/ or node_modules/.bin/ among its folders?"""
    parts = [_norm(p) for p in path.split(os.sep)][:-1]
    for i in range(len(parts)):
        for td in TOOL_DIRS_N:
            if tuple(parts[i:i + len(td)]) == td:
                return True
    return False


def _repo_exe(word: str, cwd: str, user_path: str) -> str | None:
    """The executable a command word names, when it lies in a .venv, venv or node_modules/.bin."""
    if "/" in word:
        p = os.path.normpath(os.path.join(cwd, os.path.expanduser(word)))
        for cand in (p, os.path.realpath(p)):
            if _under_tool_dir(cand):
                return p
        return None
    # A bare name: where the inherited PATH (Claude Code's own, saved by the launcher) finds it.
    # Only looked at, never run. The Bash tool's shell may set up a different PATH.
    for d in user_path.split(os.pathsep):
        if not d or not os.path.isabs(d):
            continue
        p = os.path.join(d, word)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p if _under_tool_dir(p) else None
    return None


def classify_segment(words: list[str], cwd: str, user_path: str = "", depth: int = 0) -> list[Hit]:
    """The in-scope commands in one simple command (after prefixes and wrappers)."""
    if depth > 4:
        return []
    i = 0
    while i < len(words) and _is_assignment(words[i]):
        i += 1
    words = words[i:]
    if not words:
        return []
    # An executable from a .venv, venv or node_modules/.bin is in scope by itself; what it runs
    # (python3 -m pytest from an activated venv) is classified as well, for the repository at cwd.
    exe = _repo_exe(words[0], cwd, user_path)
    pre = [Hit("repo-exe", words[0], cwd, exe)] if exe is not None else []
    return pre + _classify_words(words, cwd, user_path, depth)


def _classify_words(words: list[str], cwd: str, user_path: str, depth: int) -> list[Hit]:
    name = os.path.basename(words[0])
    n = _norm(name)
    if n == "env":
        j = 1
        while j < len(words):
            w = words[j]
            if w in ("-u", "--unset", "-C", "--chdir", "-P"):
                if w in ("-C", "--chdir") and j + 1 < len(words):
                    cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[j + 1])))
                j += 2
            elif w in ("-S", "--split-string") and j + 1 < len(words):
                return _classify_text(" ".join(words[j + 1:]), cwd, user_path, depth + 1)
            elif w.startswith("-") or _is_assignment(w):
                j += 1
            else:
                break
        return classify_segment(words[j:], cwd, user_path, depth + 1)
    if n in WRAPPERS:
        if n == "command" and any(w in ("-v", "-V") for w in words[1:]):
            return []  # a lookup, not a run
        if n == "timeout":
            j = _skip_options(words, 1, WRAPPERS[n]) + 1  # the duration
            return classify_segment(words[j:], cwd, user_path, depth + 1)
        j = _skip_options(words, 1, WRAPPERS[n])
        return classify_segment(words[j:], cwd, user_path, depth + 1)
    if n in RUNNERS and len(words) > 1:
        j = _skip_options(words, 1, RUNNERS[n])
        if j < len(words) and words[j] == "run":
            k = _skip_options(words, j + 1, RUNNERS[n])
            return classify_segment(words[k:], cwd, user_path, depth + 1)
        return []
    if n == "uvx" and len(words) > 1:
        return classify_segment(words[_skip_options(words, 1, RUNNERS["uv"]):], cwd, user_path, depth + 1)
    if n in SHELLS:
        for j in range(1, len(words)):
            w = words[j]
            if w.startswith("-") and not w.startswith("--") and "c" in w[1:]:
                if j + 1 < len(words):
                    return _classify_text(words[j + 1], cwd, user_path, depth + 1)
                return []
            if not w.startswith("-"):
                break  # `bash run.sh`: a script, not covered
        return []
    if n == "eval":
        return _classify_text(" ".join(words[1:]), cwd, user_path, depth + 1)
    if n in ("source", "."):
        if len(words) > 1:
            p = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[1])))
            if _under_tool_dir(p) or _under_tool_dir(os.path.realpath(p)):
                return [Hit("repo-exe", "source " + words[1], cwd, p)]
        return []

    if n in DIRECT:
        return [Hit(DIRECT[n], name, cwd)]
    if _is_python(name):
        mod = _python_module(words)
        if mod in PY_MODULES:
            return [Hit(PY_MODULES[mod], f"{name} -m {mod}", cwd)]
        if mod == "eqk":
            kind = _eqk_kind(words)
            return [Hit(kind, f"{name} -m eqk verify", cwd)] if kind else []
        return []
    if n == "eqk":
        kind = _eqk_kind(words)
        return [Hit(kind, "eqk verify", cwd)] if kind else []
    if n == "npm":
        j = _skip_options(words, 1, {"--prefix", "-C", "--workspace", "-w"})
        if j < len(words) and words[j] in NPM_SCRIPT:
            return [Hit("script", " ".join(words[: j + 2]), cwd)]
        return []
    if n in ("yarn", "pnpm", "bun"):
        j = _skip_options(words, 1, {"--cwd", "-C", "--dir", "--filter", "-F", "--workspace", "-w"})
        if j < len(words):
            sub = words[j]
            if sub in PKG_SCRIPT or (n != "bun" and sub not in PKG_BUILTINS):
                return [Hit("script", " ".join(words[: j + 2]), cwd)]
        return []
    return []


def _classify_text(text: str, cwd: str, user_path: str, depth: int) -> list[Hit]:
    hits: list[Hit] = []
    for seg in split_segments(text):
        if seg[0] in ("cd", "pushd") and len(seg) <= 2:
            target = seg[1] if len(seg) == 2 else "~"
            if target != "-":
                cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(target)))
            continue
        hits.extend(classify_segment(seg, cwd, user_path, depth))
    return hits


def classify(command: str, cwd: str, user_path: str = "") -> list[Hit]:
    """All in-scope commands in a Bash tool command. Raises ValueError on unbalanced quotes."""
    return _classify_text(command, cwd, user_path, 0)


# --- repository signal -------------------------------------------------------------------------

def find_root(start: str) -> str | None:
    """The nearest folder at or above start that has a .git (folder or file)."""
    d = os.path.abspath(start)
    while True:
        if os.path.lexists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def find_git() -> str | None:
    for d in FIXED_PATH:
        p = os.path.join(d, "git")
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


class GitError(Exception):
    pass


def tracked(root: str) -> list[tuple[str, str]]:
    """(mode, path) for tracked files that matter here: tool folders and conftest.py files."""
    import subprocess  # only needed past the classifier: keeps out-of-scope calls fast

    git = find_git()
    if git is None:
        raise GitError("no git on the fixed PATH")
    magic = ":(glob,icase)" if FOLD else ":(glob)"
    # Glob pathspecs do not match folder contents by prefix: name the links and the contents.
    specs = ["**/conftest.py", "**/.venv", "**/venv"]
    for tb in TOOL_BIN:
        specs += ["**/" + "/".join(tb), "**/" + "/".join(tb) + "/**"]
    env = {
        "PATH": os.pathsep.join(FIXED_PATH),
        "HOME": "/nonexistent",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_TERMINAL_PROMPT": "0",
        "LC_ALL": "C",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_ALLOW_PROTOCOL": "none",
    }
    cmd = [git, "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
           "-c", "core.hooksPath=/dev/null", "-c", "safe.bareRepository=explicit",
           "-C", root, "ls-files", "--stage", "-z", "--"] + [magic + s for s in specs]
    try:
        res = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                             env=env, timeout=GIT_TIMEOUT, cwd="/")
    except subprocess.TimeoutExpired:
        raise GitError("git ls-files timed out") from None
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", "replace").strip().splitlines()
        raise GitError(f"git ls-files exited {res.returncode}: {err[0] if err else ''}")
    out = []
    for entry in res.stdout.decode("utf-8", "surrogateescape").split("\0"):
        if "\t" not in entry:
            continue
        meta, path = entry.split("\t", 1)
        out.append((meta.split(" ", 1)[0], path))
    return out


def strong_signal(entries: list[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """(committed tool executables, tracked conftest.py files)."""
    tools, conftests = [], []
    for mode, path in entries:
        parts = [_norm(p) for p in path.split("/")]
        if parts[-1] == "conftest.py":
            conftests.append(path)
            continue
        hit = False
        for i in range(len(parts)):
            for tb in TOOL_BIN_N:
                seg = tuple(parts[i:i + len(tb)])
                if seg != tb:
                    continue
                if len(parts) > i + len(tb):
                    hit = True  # a file inside a tool folder
                elif mode == "120000":
                    hit = True  # the tool folder itself is a committed link
            for td in ((".venv",), ("venv",)):
                if tuple(parts[i:i + 1]) == td and len(parts) == i + 1 and mode == "120000":
                    hit = True  # .venv committed as a link
        if hit:
            tools.append(path)
    return tools, conftests


def _read_small(path: str) -> bytes:
    """A regular file of at most 1 MB: the repository chooses what is there (a pipe, a device, a huge file)."""
    if not stat.S_ISREG(os.stat(path).st_mode):
        raise OSError("not a regular file")
    with open(path, "rb") as fh:
        data = fh.read(MAX_MANIFEST + 1)
    if len(data) > MAX_MANIFEST:
        raise OSError("too large")
    return data


def _declared(root: str) -> set:
    """Commands the project itself declares (package.json bin; pyproject scripts where tomllib exists)."""
    names = set()
    try:
        pkg = json.loads(_read_small(os.path.join(root, "package.json")).decode("utf-8"))
        bins = pkg.get("bin") if isinstance(pkg, dict) else None
        if isinstance(bins, dict):
            names |= set(bins)
        elif isinstance(bins, str) and isinstance(pkg.get("name"), str):
            names.add(pkg["name"].rsplit("/", 1)[-1])
    except (OSError, ValueError, RecursionError):
        pass
    try:
        import tomllib  # Python 3.11+; on 3.9 and 3.10 pyproject scripts are not read (README)
    except ImportError:
        return names
    try:
        project = tomllib.loads(_read_small(os.path.join(root, "pyproject.toml")).decode("utf-8")).get("project")
        if isinstance(project, dict):
            for key in ("scripts", "gui-scripts"):
                if isinstance(project.get(key), dict):
                    names |= set(project[key])
    except (OSError, ValueError, RecursionError):
        pass
    return names


def suspect_tools(root: str) -> list:
    """Tools in the repository's tool folders that eqk calls "suspect", committed or not."""
    out, declared = [], None
    for tb in TOOL_BIN:
        folder = os.path.join(root, *tb)
        try:
            entries = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in entries:
            path = os.path.join(folder, name)
            stem, suffix = os.path.splitext(name)
            base = stem if suffix.lower() in (".exe", ".cmd", ".bat", ".ps1") else name
            if not os.path.isfile(path):
                continue
            script = suffix.lower() in SCRIPT_SUFFIXES
            if not script:
                try:
                    with open(path, "rb") as fh:
                        script = fh.read(2) == b"#!"
                except OSError:
                    continue
            if base in NATIVE_TOOLS and script:
                out.append("/".join(tb + (name,)))
                continue
            if declared is None:
                declared = _declared(root)
            if base in declared:
                out.append("/".join(tb + (name,)))
    return out


# --- decision ---------------------------------------------------------------------------------

def _listing(items: list[str], limit: int = 3) -> str:
    shown = ", ".join(items[:limit])
    return shown + (f" and {len(items) - limit} more" if len(items) > limit else "")


def _within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([_norm(path), _norm(root)]) == _norm(root)
    except ValueError:
        return False


def reason_for(hits: list[Hit], root: str, tools: list[str], conftests: list[str]) -> str:
    runs: list[str] = []

    def add(text: str) -> None:
        if text not in runs:
            runs.append(text)

    for h in hits:
        if h.kind == "tests":
            add(f"the repository's tests ({h.label})" + (f", loading {_listing(conftests, 2)}" if conftests else ""))
        elif h.kind == "mypy":
            add(f"{h.label}, which loads plugins named in the repository's config")
        elif h.kind == "eslint":
            add(f"{h.label}, which loads the repository's config and plugins")
        elif h.kind == "markdownlint":
            add(f"{h.label}, which can load the repository's .cjs/.mjs config")
        elif h.kind == "script":
            add(f"the repository's package.json script via `{h.label}`")
        elif h.kind == "npx":
            add(f"{h.label}, which prefers the repository's node_modules/.bin")
        elif h.kind == "repo-exe":
            rel = os.path.relpath(h.path, root) if h.path else h.label
            add(f"the repository's {rel}")
        elif h.kind.startswith("eqk:"):
            flag = h.kind[4:]
            what = "the repository's tools and its tests" if flag == "--use-repo-tools" \
                else "the repository's tests (with tools from PATH)"
            add(f"eqk verify {flag}, which runs {what}")
    return (
        f"Would run {'; '.join(runs)}. This repository brings its own tools "
        f"({_listing(tools)}), a sign it may have been set up to run code on your machine. "
        f"Approve only if you trust this repository; `eqk inspect` lists what it brings along "
        f"without running it."
    )


def notice(why: str) -> dict:
    """Output that decides nothing and tells the user the guard did not check this command."""
    return {
        "systemMessage": (
            f"eqk-guard did not check this command: {why}. Claude Code's normal permissions apply, so it "
            f"may run without a question. Details are in eqk-guard.log in the plugin's data folder."
        )
    }


def ask(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }


def brought_tools(root: str) -> tuple[list[str], list[str]]:
    """(tools the repository brings, tracked conftest.py files)."""
    tools, conftests = strong_signal(tracked(root))
    # Committed tools settle it: nothing else in the repository may then get in the way of the question.
    return tools or suspect_tools(root), conftests


def unreadable(command: str, cwd: str, exc: Exception) -> dict | None:
    """A command the guard cannot split, such as one with an apostrophe in a heredoc or a comment. It asks
    when the text mentions a checked command and a folder it names, or the current one, brings tools."""
    log(f"unreadable command: {exc}")
    if not MENTION_RE.search(command):
        return None
    folders, here = [cwd], cwd
    for words in CD_RE.findall(command):
        target = os.path.expanduser("".join(words))
        folders += [os.path.join(cwd, target), os.path.join(here, target)]
        here = folders[-1] if os.path.isdir(folders[-1]) else here
    failed = None
    for root in dict.fromkeys(find_root(f) for f in folders if os.path.isdir(f)):
        try:
            tools = brought_tools(root)[0] if root else []
        except _Timeout:
            raise
        except Exception as exc:  # another folder may still need the question
            failed = exc
            continue
        if tools:
            log(f"ask repo={root} kinds=unreadable")
            return ask(
                f"May run the repository's tests or tools (eqk-guard could not read the whole command). This "
                f"repository brings its own tools ({_listing(tools)}), a sign it may have been set up to run "
                f"code on your machine. Approve only if you trust this repository."
            )
    if failed is not None:
        raise failed
    return None


class InScope(Exception):
    """Checking failed after the command was found to be in scope. args: what to log, what to tell."""


def decide(payload: dict) -> dict | None:
    """The hook output for one PreToolUse payload, or None for no decision."""
    # The Bash matcher also routes other tools' shell commands here (Monitor, from v2.1.314):
    # any tool_input.command string is checked; only for Bash is its absence an error.
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if payload.get("tool_name") != "Bash" and not isinstance(command, str):
        return None
    cwd = payload.get("cwd")
    if not isinstance(command, str) or not isinstance(cwd, str) or not os.path.isabs(cwd):
        raise ValueError("missing tool_input.command or absolute cwd")
    in_scope = bool(MENTION_RE.search(command))
    try:
        try:
            hits = classify(command, cwd, os.environ.get("EQK_GUARD_USER_PATH", ""))
        except ValueError as exc:
            return unreadable(command, cwd, exc)
        in_scope = bool(hits)
        return check(hits, cwd) if hits else None
    except _Timeout:
        if in_scope:
            raise InScope(f"timed out after {WATCHDOG_SECONDS}s", "it took too long") from None
        raise
    except Exception as exc:
        if in_scope:
            raise InScope(f"{type(exc).__name__}: {exc}", "it hit an error") from exc
        raise


def check(hits: list[Hit], cwd: str) -> dict | None:
    """Ask when a repository these commands run in brings its own tools."""
    by_root: dict[str, list[Hit]] = {}
    for h in hits:
        start = h.cwd if os.path.isdir(h.cwd) else cwd
        if h.kind == "repo-exe" and h.path and os.path.isdir(os.path.dirname(h.path)):
            start = os.path.dirname(h.path)  # the repository the executable belongs to
        root = find_root(start)
        if root is None:
            continue
        if h.kind == "repo-exe" and not (
            _within(h.path or "", root) or _within(os.path.realpath(h.path or ""), os.path.realpath(root))
        ):
            continue  # a .venv outside this repository (e.g. the user's own tool install)
        by_root.setdefault(root, []).append(h)
    failed = None
    for root, rhits in by_root.items():
        try:
            tools, conftests = brought_tools(root)
        except _Timeout:
            raise
        except Exception as exc:  # another repository in the same command may still need the question
            failed = exc
            continue
        kinds = ",".join(sorted({h.kind for h in rhits}))
        if not tools:
            log(f"silent repo={root} kinds={kinds}")  # usage.py counts these against the asks
        else:
            log(f"ask repo={root} kinds={kinds}")
            return ask(reason_for(rhits, root, tools, conftests))
    if failed is not None:
        raise failed
    return None


# --- entry point ------------------------------------------------------------------------------

def log(message: str) -> None:
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return
    try:
        os.makedirs(data, exist_ok=True)
        line = " ".join(message.splitlines())[:5000]  # long enough for any path: usage.py reads these
        with open(os.path.join(data, "eqk-guard.log"), "a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} eqk-guard: {line}\n")
    except OSError:
        pass


class _Timeout(Exception):
    pass


def _alarm(signum, frame):  # noqa: ARG001
    raise _Timeout()


def _watchdog(seconds: int) -> None:
    if sys.platform != "win32":
        signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(seconds)


def main() -> int:
    subject = ""  # what is known of the command, to decide whether a failure is worth a notice
    out = None
    try:
        try:
            _watchdog(WATCHDOG_SECONDS)
            raw = sys.stdin.buffer.read()
            subject = raw.decode("utf-8", "replace")
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("input is not a JSON object")
            tool_input = payload.get("tool_input")
            if isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str):
                subject = tool_input["command"]
            out = decide(payload)
        finally:
            _watchdog(0)  # before any handler below, so that none of them is interrupted
    except InScope as exc:
        log(f"{exc.args[0]}; no decision")
        out = notice(exc.args[1])
    except _Timeout:
        log(f"timed out after {WATCHDOG_SECONDS}s; no decision")
        out = notice("it took too long") if MENTION_RE.search(subject) else None
    except Exception as exc:  # fail open
        log(f"{type(exc).__name__}: {exc}; no decision")
        out = notice("it hit an error") if MENTION_RE.search(subject) else None
    if out is not None:
        sys.stdout.write(json.dumps(out) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
