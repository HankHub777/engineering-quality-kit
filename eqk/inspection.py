"""`eqk inspect`: read-only detection of languages, existing quality config, CI and tools."""

from __future__ import annotations

import configparser
import json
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


def detect(root: Path) -> dict:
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
        "eqk": [".quality/eqk.json"] if (root / ".quality/eqk.json").is_file() else [],
    }
    warnings: list[str] = []
    if len(files) >= util.MAX_FILES:
        warnings.append(f"file scan stopped at {len(files)} files; language/config detection may be incomplete")
    if pyproject.get("__unparseable__"):
        warnings.append("pyproject.toml could not be parsed; config detection may be incomplete")
    if pkg.get("__unparseable__"):
        warnings.append("package.json could not be parsed; npm test script detection may be incomplete")
    warnings += _ruff_extends_outside(root, tool_tbl)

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


def tool_availability(root: Path) -> dict:
    names = sorted({c["tool"] for p in profiles_mod.list_ids() for c in profiles_mod.load(p)["checks"]})
    out = {}
    for name in names:
        path, source = resolve_tool(name, root)
        out[name] = {"available": path is not None, "source": source}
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
        lines.append(f"  - {name}: {'found (' + t['source'] + ')' if t['available'] else 'NOT FOUND'}")
    sp = info["suggested_profile"]
    lines += ["", f"Suggested profile: {sp['id']} ({sp['reason']})", f"Next: eqk plan --profile {sp['id']}"]
    return "\n".join(lines)
