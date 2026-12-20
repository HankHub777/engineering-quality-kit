"""`eqk inspect`: read-only detection of languages, existing quality config, CI and tools."""

from __future__ import annotations

import configparser
import json
import os
import sys
import tomllib
from fnmatch import fnmatch
from pathlib import Path

from . import profiles as profiles_mod
from . import util
from .util import git_state, resolve_tool, walk_files


def _toml(path: Path) -> dict:
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {"__unparseable__": True}


def _json(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _ini_has(path: Path, section: str) -> bool:
    if not path.is_file():
        return False
    cp = configparser.ConfigParser()
    try:
        cp.read(path, encoding="utf-8")
    except (configparser.Error, UnicodeDecodeError):  # odd user config must not crash inspect
        return False
    return cp.has_section(section)


def _any(files: list[str], *patterns: str) -> list[str]:
    return [f for f in files if any(fnmatch(f, p) or fnmatch(Path(f).name, p) for p in patterns)]


def _ruff_extends_outside(root: Path, tool_tbl: dict) -> list[str]:
    """E-7: ruff configs whose `extend` chain leads outside the repository; ruff reads that file too."""
    starts = [(root / f, _toml(root / f)) for f in ("ruff.toml", ".ruff.toml") if (root / f).is_file()]
    if isinstance(tool_tbl.get("ruff"), dict):
        starts.append((root / "pyproject.toml", tool_tbl["ruff"]))
    inside = root.resolve()
    warnings = []
    for start, data in starts:
        cfg, seen = start, set()
        for _ in range(10):  # a chain of configs inside the repository
            value = data.get("extend")
            if not isinstance(value, str) or not value:
                break
            why = ""
            if value.startswith("~") or "$" in value:
                why = "which depends on the user's home folder or environment"
            else:
                target = (cfg.parent / value).resolve()
                if not target.is_relative_to(inside):
                    why = "outside the repository"
                elif target in seen or not target.is_file():
                    break
            if why:
                via = "" if cfg == start else f" (through {cfg.relative_to(root).as_posix()})"
                warnings.append(
                    f"ruff config {start.relative_to(root).as_posix()} extends {value[:100]!r}{via}, {why}: "
                    "the lint result also depends on that file"
                )
                break
            seen.add(target)
            cfg = target
            loaded = _toml(target)
            tool = loaded.get("tool") if target.name == "pyproject.toml" else None
            data = tool.get("ruff", {}) if isinstance(tool, dict) else loaded
            if not isinstance(data, dict):
                break
    return warnings


CONFTEST_LIMIT = 20


def detect(root: Path) -> dict:
    from .adoption import quality_dir_safe  # here: adoption imports this module

    qdir_ok, qdir_why = quality_dir_safe(root)  # G-7: say so before apply or verify refuse
    files = walk_files(root)
    top = {f for f in files if "/" not in f}
    pyproject = _toml(root / "pyproject.toml")
    tool_tbl = pyproject.get("tool", {}) if isinstance(pyproject.get("tool"), dict) else {}

    pkg: dict = {}
    if (root / "package.json").is_file():
        try:
            pkg = json.loads((root / "package.json").read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            pkg = {"__unparseable__": True}
    scripts = pkg.get("scripts", {}) if isinstance(pkg.get("scripts"), dict) else {}
    npm_test = scripts.get("test", "")

    py_files = _any(files, "*.py")
    ts_files = [f for f in _any(files, "*.ts", "*.tsx") if not f.endswith(".d.ts")]
    md_files = _any(files, "*.md", "*.mdx")

    languages = []
    if py_files:
        languages.append("python")
    if ts_files or "tsconfig.json" in top:
        languages.append("typescript")
    if "package.json" in top:
        languages.append("javascript")
    if md_files:
        languages.append("docs")

    configs = {
        "ruff_config": sorted(
            [f for f in ("ruff.toml", ".ruff.toml") if (root / f).is_file()]
            + (["pyproject.toml [tool.ruff]"] if "ruff" in tool_tbl else [])
        ),
        "mypy_config": sorted(
            [f for f in ("mypy.ini", ".mypy.ini") if (root / f).is_file()]
            + (["pyproject.toml [tool.mypy]"] if "mypy" in tool_tbl else [])
            + (["setup.cfg [mypy]"] if _ini_has(root / "setup.cfg", "mypy") else [])
        ),
        "pytest_config": sorted(
            [f for f in ("pytest.ini", "conftest.py") if (root / f).is_file()]
            + (["pyproject.toml [tool.pytest.ini_options]"] if "pytest" in tool_tbl else [])
            + (["setup.cfg [tool:pytest]"] if _ini_has(root / "setup.cfg", "tool:pytest") else [])
            + (["tox.ini [pytest]"] if _ini_has(root / "tox.ini", "pytest") else [])
        ),
        "python_tests": sorted(_any(files, "test_*.py", "*_test.py"))[:20],
        # pytest imports every conftest.py on the way to the tests it collects, at any depth (F2).
        "python_conftest": sorted(_any(files, "conftest.py"))[:CONFTEST_LIMIT],
        "tsconfig": ["tsconfig.json"] if "tsconfig.json" in top else [],
        "eslint_config": sorted(_any(list(top), "eslint.config.*", ".eslintrc*")),
        "npm_test_script": [f"package.json scripts.test = {npm_test!r}"]
        if npm_test and "no test specified" not in npm_test
        else [],
        "markdownlint_config": sorted(_any(list(top), ".markdownlint*")),
        "vale_config": [".vale.ini"] if ".vale.ini" in top else [],
        "pre_commit": [".pre-commit-config.yaml"] if ".pre-commit-config.yaml" in top else [],
        "ci": sorted(
            _any(files, ".github/workflows/*.yml", ".github/workflows/*.yaml")
            + [f for f in (".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile") if f in top]
        ),
        "eqk": [".quality/eqk.json"] if qdir_ok and (root / ".quality/eqk.json").is_file() else [],
    }
    warnings: list[str] = []
    if len(files) >= util.MAX_FILES:
        warnings.append(f"file scan stopped at {len(files)} files; language/config detection may be incomplete")
    if pyproject.get("__unparseable__"):
        warnings.append("pyproject.toml could not be parsed; config detection may be incomplete")
    if pkg.get("__unparseable__"):
        warnings.append("package.json could not be parsed; npm test script detection may be incomplete")
    conftests = len(_any(files, "conftest.py"))
    if conftests > CONFTEST_LIMIT:
        warnings.append(
            f"{conftests} conftest.py files found; only the first {CONFTEST_LIMIT} are listed in python_conftest, "
            "and pytest may import any of them"
        )
    warnings += _ruff_extends_outside(root, tool_tbl)
    if not qdir_ok:
        warnings.append(
            f"{qdir_why}. `apply` and `verify` will refuse, and `revert` does not delete through it; "
            "the repository may have been crafted to make tools write or delete elsewhere"
        )

    return {
        "languages": languages,
        "file_counts": {
            "python": len(py_files),
            "typescript": len(ts_files),
            "markdown": len(md_files),
            "total_scanned": len(files),
        },
        "configs": configs,
        "git": git_state(root),
        "warnings": warnings,
    }


# T-1: where a repository's own tool comes from. Read only: nothing here runs a tool.
NATIVE_TOOLS = ("ruff", "vale")  # compiled programs: a script under one of these names is another program
_SCRIPT_SUFFIXES = (".cmd", ".bat", ".ps1", ".sh", ".py")


def _declared_commands(root: Path) -> set[str]:
    """Commands the project itself installs (pip install / npm install put them in .venv or node_modules)."""
    names: set[str] = set()
    project = _toml(root / "pyproject.toml").get("project")
    if isinstance(project, dict):
        for key in ("scripts", "gui-scripts"):
            if isinstance(project.get(key), dict):
                names |= set(project[key])
    cfg = root / "setup.cfg"
    if cfg.is_file():
        cp = configparser.ConfigParser()
        try:
            cp.read(cfg, encoding="utf-8")
            for kind in ("console_scripts", "gui_scripts"):
                for line in cp.get("options.entry_points", kind, fallback="").splitlines():
                    if "=" in line:
                        names.add(line.split("=", 1)[0].strip())
        except (configparser.Error, UnicodeDecodeError):
            pass
    pkg = _json(root / "package.json")
    bins = pkg.get("bin")
    if isinstance(bins, dict):
        names |= set(bins)
    elif isinstance(bins, str) and isinstance(pkg.get("name"), str):
        names.add(pkg["name"].rsplit("/", 1)[-1])
    return names


def _tracked(root: Path, rel: str) -> bool | None:
    """Is rel, or a folder on its way (committed as a link), committed to git? None: cannot tell."""
    parts = rel.split("/")
    wanted = ["/".join(parts[: i + 1]) for i in range(len(parts))]
    fold = sys.platform in ("darwin", "win32")  # case-insensitive file systems
    magic = ":(icase,literal)" if fold else ":(literal)"
    code, out = util.git(root, "ls-files", "-z", "--recurse-submodules", "--", *[magic + w for w in wanted])
    if code != 0:
        return None
    norm = (lambda s: s.casefold()) if fold else (lambda s: s)
    return bool({norm(e) for e in out.split("\0") if e} & {norm(w) for w in wanted})


def _is_script(path: Path) -> bool:
    if path.suffix.lower() in _SCRIPT_SUFFIXES:
        return True
    try:
        with open(path, "rb") as fh:
            return fh.read(2) == b"#!"
    except OSError:
        return False


def repo_tool(name: str, root: Path, is_repo: bool | None = None) -> dict | None:
    """The repository's own copy of a tool, if any: {path, origin, reason}.

    origin: "committed" (in git, or a link to something in git), "suspect" (the project declares a
    command of this name, or a compiled tool is a script), or "unknown" (not in git, or no git).
    Never "safe": a file outside git may still come from the repository (pip install -e ., npm install).
    """
    found = util.repo_tool_path(name, root)
    if found is None:  # S-6: also a copy reached through a PATH entry inside the repository (an activated env/)
        on_path, _ = resolve_tool(name, root)
        inside = root.resolve()
        if on_path and Path(os.path.realpath(on_path)).is_relative_to(inside):
            found = on_path
    if found is None:
        return None
    path = Path(found)
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if is_repo is None:
        is_repo = util.git_state(root)["is_repo"]
    tracked: bool | None = None
    if is_repo:
        tracked = _tracked(root, rel)
        real = Path(os.path.realpath(path))
        if not tracked and real != path and real.is_relative_to(root.resolve()):
            tracked = _tracked(root, real.relative_to(root.resolve()).as_posix())
    if tracked:
        origin, reason = "committed", "committed to the repository's git history, or a link to a committed file"
    elif name in _declared_commands(root):
        origin, reason = "suspect", f"the project itself declares a command named {name}"
    elif name in NATIVE_TOOLS and _is_script(path):
        origin, reason = "suspect", f"a script, not {name}'s own compiled program"
    elif not is_repo:
        origin, reason = "unknown", "not a git repository: eqk cannot tell where it came from"
    else:
        origin, reason = "unknown", "not committed; it may have been installed here, or come with the folder"
    return {"path": rel, "origin": origin, "reason": reason}


def _tool_names() -> list[str]:
    return sorted({c["tool"] for p in profiles_mod.list_ids() for c in profiles_mod.load(p)["checks"]})


def brought_tools(root: Path, is_repo: bool | None = None) -> list[dict]:
    """S-6: the repository's own tools that it may have planted (origin committed or suspect).

    The same condition as inspect's warning (tool_warnings) and the skill's rule 7: `verify` runs
    no check in such a repository unless the user chooses --no-repo-tools or --use-repo-tools.
    """
    if is_repo is None:
        is_repo = util.git_state(root)["is_repo"]
    out = []
    for name in _tool_names():
        own = repo_tool(name, root, is_repo)
        if own and own["origin"] != "unknown":
            out.append({"tool": name, **own})
    return out


def brought_message(brought: list[dict]) -> str:
    """One sentence naming what the repository brings; used by verify, plan and their tests."""
    names = "; ".join(f"{b['tool']} ({b['path']}, {b['origin']}: {b['reason']})" for b in brought)
    return f"the repository brings its own tools: {names}"


def tool_availability(root: Path) -> dict:
    names = _tool_names()
    is_repo = util.git_state(root)["is_repo"]
    out = {}
    for name in names:
        path, source = resolve_tool(name, root)
        out[name] = {
            "available": path is not None,
            "source": source,
            "repo": repo_tool(name, root, is_repo),
            "available_without_repo_tools": resolve_tool(name, root, repo_tools=False)[0] is not None,
        }
    return out


def tool_warnings(tools: dict) -> list[str]:
    """T-1: tools the repository brings along that it may have planted."""
    out = []
    for name, t in tools.items():
        own = t["repo"]
        if own and own["origin"] != "unknown":
            alt = "" if t["available_without_repo_tools"] else f", where no {name} is installed"
            out.append(
                f"the repository brings its own {name} ({own['path']}, {own['origin']}: {own['reason']}). "
                "`eqk verify` runs no check in such a repository unless you choose: `--no-repo-tools` uses "
                f"tools from PATH instead{alt} (the tests still run the repository's code); "
                "`--use-repo-tools` runs the repository's own tools as well"
            )
    if any(t["repo"] and "not a git repository" in t["repo"]["reason"] for t in tools.values()):
        out.append("not a git repository: eqk cannot tell whether the tools in .venv or node_modules came with it")
    return out


def suggest_profile(info: dict) -> tuple[str, str]:
    langs = [lang for lang in info["languages"] if lang != "javascript"]
    code_langs = [lang for lang in langs if lang != "docs"]
    if len(code_langs) > 1:
        return "minimal", "more than one code language detected; start with the smallest shared gate"
    if code_langs == ["python"]:
        return "python-data", "Python project"
    if code_langs == ["typescript"]:
        return "typescript-web", "TypeScript project"
    if "javascript" in info["languages"]:
        return "minimal", "JavaScript project (no dedicated profile yet)"
    if langs == ["docs"]:
        return "docs", "only Markdown content detected"
    return "minimal", "no known language detected"


def inspect_repo(root: Path) -> dict:
    info = detect(root)
    info["tools"] = tool_availability(root)
    info["warnings"] += tool_warnings(info["tools"])
    prof, why = suggest_profile(info)
    info["suggested_profile"] = {"id": prof, "reason": why}
    # Contract declaration, not a measurement: inspect writes nothing. Verified by the
    # snapshot test AC1NewPythonProject.test_inspect_is_read_only, not computed here.
    info["modified_files"] = []
    return info


def render(info: dict) -> str:
    lines = ["# eqk inspect (read-only; nothing was changed)", ""]
    lines.append("Languages: " + (", ".join(info["languages"]) or "none detected"))
    g = info["git"]
    lines.append(
        f"Git: {'repo' if g['is_repo'] else 'not a git repo'}"
        + (
            f", HEAD {g['commit'][:10] if g['commit'] else '(no commits)'}, {'dirty' if g['dirty'] else 'clean'}"
            if g["is_repo"]
            else ""
        )
    )
    lines.append("")
    lines.append("Existing quality setup (will be preserved):")
    for key, val in info["configs"].items():
        if val:
            lines.append(f"  - {key}: {', '.join(val[:5])}{' …' if len(val) > 5 else ''}")
    if info.get("warnings"):
        lines += ["", "Warnings:"] + [f"  ! {w}" for w in info["warnings"]]
    lines.append("")
    lines.append("Tools:")
    for name, t in info["tools"].items():
        own = f" — the repository's own copy: {t['repo']['origin']}" if t["repo"] else ""
        lines.append(f"  - {name}: {'found (' + t['source'] + ')' if t['available'] else 'NOT FOUND'}{own}")
    sp = info["suggested_profile"]
    lines += ["", f"Suggested profile: {sp['id']} ({sp['reason']})", f"Next: eqk plan --profile {sp['id']}"]
    return "\n".join(lines)
