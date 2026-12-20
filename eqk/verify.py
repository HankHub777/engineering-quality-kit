"""`eqk verify`: run existing tools, record evidence, never report un-run checks as passed."""

from __future__ import annotations

import json
import os
import re
import secrets
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime, UTC
from pathlib import Path

from . import __version__
from . import profiles as profiles_mod
from .adoption import CONFIG, QUALITY_DIR, check_applicability, quality_dir_safe
from .inspection import NATIVE_TOOLS, brought_message, brought_tools, detect, repo_tool
from .util import UsageError, _find_in, git_state, project_id, redact, resolve_tool, tool_path_dirs

SCHEMA_VERSION = "0.2"
MAX_SUMMARY_LINES = 15
LOCATION_RE = re.compile(r"[\w./-]+\.\w+(:\d+(:\d+)?:|\(\d+,\d+\))")  # a.py:1:2:  /  a.ts(1,2)
ERROR_HINTS = ("error", "fail", "found", "✖", "×", "mismatch", "would reformat")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _summarize(output: str) -> list[str]:
    lines = [ln.strip() for ln in output.splitlines() if ln.strip()]
    located = [ln for ln in lines if LOCATION_RE.search(ln)]  # file:line findings first
    hits = [ln for ln in lines if any(h in ln.lower() for h in ERROR_HINTS)]
    chosen = (located + [h for h in hits if h not in located])[:MAX_SUMMARY_LINES] or lines[-MAX_SUMMARY_LINES:]
    return [ln[:300] for ln in chosen]


def _text(data: bytes | str | None) -> str:
    """TimeoutExpired carries bytes on POSIX even with text=True."""
    if isinstance(data, bytes):
        return data.decode("utf-8", "replace")
    return data or ""


def _tool_version(exe: str, root: Path, env: dict | None = None) -> str | None:
    try:
        p = subprocess.run(
            [exe, "--version"], cwd=root, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=30
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = (p.stdout or p.stderr).strip().splitlines()
    return redact(out[0], root)[:100] if out else None


# How a Python program names its interpreter (G-4): a shebang, pip's /bin/sh wrapper for long
# paths, or the shebang appended to a Windows launcher (.exe). Anything else: not determined.
_SHEBANG_RE = re.compile(rb"#![ \t]*(\S+)(?:[ \t]+(\S+))?")
_SH_EXEC_RE = re.compile(rb"'''exec' (?:\"([^\"\r\n]+)\"|(\S+))")  # pip quotes a path with spaces
_LAUNCHER_RE = re.compile(rb'#!"?([A-Za-z]:[\\/][^"\r\n]*?pythonw?\.exe)"?\r?\n', re.IGNORECASE)
_PY_VERSION = "import sys; print('%d.%d.%d' % sys.version_info[:3])"


def _interpreter(data: bytes, path_dirs: list[str]) -> str | None:
    """The Python interpreter named at the start of a tool's file, or None (env: looked up in path_dirs)."""
    if data.startswith(b"#!"):
        m = _SHEBANG_RE.match(data.split(b"\n", 1)[0].rstrip(b"\r"))
        if not m:
            return None
        prog, arg = m.group(1), m.group(2)
        if prog.endswith(b"/env") and arg:
            found = _find_in(arg.decode("utf-8", "replace"), path_dirs)
            return found if found and os.path.basename(found).startswith("python") else None
        if prog in (b"/bin/sh", b"/bin/bash"):
            sh = _SH_EXEC_RE.search(data[:4096])
            prog = (sh.group(1) or sh.group(2)) if sh else b""
        text = prog.decode("utf-8", "replace")
        return text if os.path.basename(text).startswith("python") else None
    m = _LAUNCHER_RE.search(data)
    return m.group(1).decode("utf-8", "replace") if m else None


def _tool_python(exe: str, root: Path, env: dict | None = None) -> str | None:
    """The Python version a tool runs on, or None if it is not a Python program or unknown."""
    try:
        if os.path.getsize(exe) > 4 * 1024 * 1024:  # a native binary (ruff), not a script or launcher
            return None
        with open(exe, "rb") as fh:
            interp = _interpreter(fh.read(), (env or os.environ).get("PATH", os.defpath).split(os.pathsep))
        if not interp or not os.path.isfile(interp):
            return None
        p = subprocess.run(
            [interp, "-I", "-c", _PY_VERSION], cwd=root, env=env, capture_output=True, encoding="utf-8", timeout=30
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    out = p.stdout.strip()
    return out if p.returncode == 0 and re.fullmatch(r"\d+\.\d+\.\d+", out) else None


def _declared_python(root: Path) -> str | None:
    """major.minor from .python-version, if the repository has one."""
    f = root / ".python-version"
    try:
        if not f.is_file():  # not a FIFO or a device behind a link
            return None
        with open(f, encoding="utf-8", errors="replace") as fh:
            first = fh.read(200).strip().splitlines()
    except OSError:
        return None
    m = re.match(r"(\d+\.\d+)(\.|$)", first[0]) if first else None
    return m.group(1) if m else None


def _tool_env(out_dir: Path, root: Path | None = None, repo_tools: bool = True) -> dict:
    """Keep known tool caches out of the repo tree (verify should leave no residue).

    Without repo_tools, PATH holds no entry inside the repository (E-2).
    """
    env = dict(os.environ)
    if not repo_tools and root is not None:
        env["PATH"] = os.pathsep.join(tool_path_dirs(root, False))
    cache = out_dir / "cache"
    env["RUFF_CACHE_DIR"] = str(cache / "ruff")
    env["MYPY_CACHE_DIR"] = str(cache / "mypy")
    env["PYTEST_ADDOPTS"] = (env.get("PYTEST_ADDOPTS", "") + " -p no:cacheprovider").strip()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # eqk reads tool output as UTF-8; Python tools on Windows would write the ANSI code page.
    # Not PYTHONUTF8: that also changes open() in the project's own tests, so a run under eqk
    # could pass where the same run without eqk fails.
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _blank(check: dict, gate: bool) -> dict:
    return {
        "check_id": check["id"],
        "tool": {"name": check["tool"], "version": None, "source": None, "python": None},
        "gate": gate,
        "execution_status": "not_run",
        "result_status": "unknown",
        "started_at": None,
        "duration_ms": None,
        "exit_code": None,
        "evidence_ref": None,
        "summary": {"errors": [], "warnings": []},
        "limitations": [],
    }


def _communicate(p: subprocess.Popen[str], timeout: float) -> tuple[str, str]:
    """p.communicate(timeout) that Ctrl+C can interrupt on Windows.

    There communicate() waits for reader threads, and older Pythons (seen on 3.11) deliver
    KeyboardInterrupt only when such a wait returns. Calling it again loses no output.
    """
    if sys.platform != "win32":
        return p.communicate(timeout=timeout)
    end = time.monotonic() + timeout
    while True:
        left = end - time.monotonic()
        try:
            return p.communicate(timeout=min(0.5, max(left, 0)))
        except subprocess.TimeoutExpired:
            if left <= 0.5:
                raise


def run_check(
    check: dict,
    root: Path,
    info: dict,
    out_dir: Path,
    run_id: str,
    skip: set[str],
    only: set[str] | None,
    timeout: int,
    repo_tools: bool = True,
    blocked: bool = False,
) -> dict:
    r = _blank(check, check["gate"])
    applicable, why = check_applicability(check, info)
    if not applicable:
        r["result_status"] = "not_applicable"
        r["limitations"].append(why)
        return r
    if check["id"] in skip or (only is not None and check["id"] not in only):
        r["limitations"].append("not run: excluded by --skip/--only; this is NOT a pass")
        return r
    if blocked:  # S-6: see the report's limitations for what the repository brings and the choices
        r["limitations"].append(
            "not run: the repository brings its own tools, so eqk ran nothing (see the report's limitations); "
            "this is NOT a pass"
        )
        return r

    exe, source = resolve_tool(check["tool"], root, repo_tools)
    own = None
    if not repo_tools:
        _, own = resolve_tool(check["tool"], root)
        own = own if own != "PATH" else None
        if own:
            r["limitations"].append(  # E-5: a failure here may be the environment, not the code
                f"the repository's own {check['tool']} ({own}) was not used: --no-repo-tools; the tool from PATH "
                "may not see packages installed in the repository's environment, so a failure can come from that"
            )
        if check["tool"] == "npm":  # E-3: npm adds the repository's tools to the script's PATH itself
            r["limitations"].append(
                "npm runs the test script with the repository's node_modules/.bin first on PATH; "
                "--no-repo-tools does not change that"
            )
    if exe is None:
        r["execution_status"] = "unavailable"
        where = "repo .venv/venv, node_modules/.bin or PATH"
        if not repo_tools:  # E-4: say where eqk looked, not where it did not
            skipped = "; the repository's own copy was not used" if own else ""
            where = f"PATH outside the repository (--no-repo-tools{skipped})"
        r["summary"]["errors"].append(
            f"tool '{check['tool']}' not found in {where}; "
            f"eqk does not install tools. Install: {check.get('install_hint', 'n/a')}"
        )
        r["limitations"].append("check could not run; result unknown")
        return r
    env = _tool_env(out_dir, root, repo_tools)
    r["tool"].update(version=_tool_version(exe, root, env), source=source, python=_tool_python(exe, root, env))
    # T-3: the repository's own copy ran (from .venv/venv/node_modules, or a PATH entry inside it)
    mine = repo_tool(check["tool"], root, info.get("git", {}).get("is_repo"))
    if mine and os.path.realpath(exe) == os.path.realpath(root / mine["path"]):
        if mine["origin"] != "unknown":
            r["limitations"].append(
                f"ran the repository's own {check['tool']} ({mine['path']}, {mine['origin']}: {mine['reason']})"
            )
    if check["tool"] == "ruff" and not info["configs"].get("ruff_config"):  # E-6
        r["limitations"].append(
            "the repository has no ruff config: ruff may use one from a parent folder or the user's own "
            "(~/.config/ruff), so the result can differ between machines"
        )
    if check["tool"] in NATIVE_TOOLS and r["tool"]["python"]:  # E-8
        r["limitations"].append(
            f"this {check['tool']} ({source}) is a Python script running on Python {r['tool']['python']}, "
            f"not {check['tool']}'s own program: check where it comes from before trusting the result"
        )
    declared, py = _declared_python(root), r["tool"]["python"]
    if declared and py and not (py + ".").startswith(declared + "."):
        r["limitations"].append(f"ran on Python {py}; the repository's .python-version asks for {declared}")

    started = time.monotonic()
    r["started_at"] = _now()
    posix = os.name == "posix"
    try:
        # Own process group on POSIX so a timeout also kills what the tool started (npm -> node).
        p = subprocess.Popen(
            [exe, *check["args"]],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            start_new_session=posix,
        )

        def kill_group() -> None:
            if sys.platform != "win32":  # sys.platform, not os.name: mypy narrows on it
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except OSError:
                    p.kill()
            else:
                # No process groups: /T ends the tree (npm.cmd -> node), whose children
                # otherwise keep the pipe open and the output is lost.
                # Absolute path: a bare name would be looked up in the current directory first.
                taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
                try:
                    subprocess.run(
                        [taskkill, "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=10, check=False
                    )
                except (OSError, subprocess.TimeoutExpired):
                    pass
                p.kill()

        try:
            stdout, stderr = _communicate(p, timeout)
            code, output = p.returncode, _text(stdout) + _text(stderr)
        except subprocess.TimeoutExpired:
            kill_group()
            try:
                stdout, stderr = p.communicate(timeout=5)
            except subprocess.TimeoutExpired as e:
                # A descendant that left the group (setsid) still holds the pipe: stop reading.
                stdout, stderr = _text(e.output), _text(e.stderr)
                for pipe in (p.stdout, p.stderr):
                    if pipe is not None:
                        pipe.close()
                try:
                    p.wait(timeout=1)  # reap the killed child here, not when Popen is collected
                except subprocess.TimeoutExpired:
                    pass
                r["limitations"].append(
                    "output after the timeout could not be fully collected; a descendant process may still be running"
                )
            code, output = None, f"timed out after {timeout}s\n" + _text(stdout) + _text(stderr)
        except BaseException:
            # Ctrl+C reaches only eqk's foreground group, not the tool's own session: stop the
            # tool too, then let the interrupt stop eqk (no report is written).
            kill_group()
            try:
                p.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise
    except OSError as e:
        r["execution_status"] = "unavailable"
        r["started_at"] = None
        r["summary"]["errors"].append(redact(f"could not start {check['tool']}: {e}", root))
        return r
    r["duration_ms"] = int((time.monotonic() - started) * 1000)
    r["execution_status"] = "executed"
    r["exit_code"] = code

    output = redact(output, root)
    ev_rel = f"evidence/{run_id}/{check['id']}.log"
    ev = out_dir / ev_rel
    ev.parent.mkdir(parents=True, exist_ok=True)
    ev.write_text(f"$ {check['tool']} {' '.join(check['args'])}\n# exit={code}\n{output}", encoding="utf-8")
    r["evidence_ref"] = ev_rel

    if code is None:
        r["result_status"] = "unknown"
        r["limitations"].append(f"timed out after {timeout}s")
        return r
    if code < 0:  # POSIX: killed by a signal (e.g. -9 from the OOM killer): no verdict from any tool
        r["result_status"] = "unknown"
        r["limitations"].append(f"terminated by signal {-code}; the tool produced no verdict")
        r["summary"]["warnings"] = _summarize(output)
        return r
    mapped = check.get("exit_codes", {"0": "pass"}).get(str(code))
    if mapped is None:
        mapped = "fail" if check["gate"] else "warning"
    r["result_status"] = mapped
    summary = _summarize(output)
    if mapped == "fail":
        r["summary"]["errors"] = summary
    elif mapped in ("warning", "unknown"):
        r["summary"]["warnings"] = summary
        if mapped == "unknown":
            r["limitations"].append(
                f"exit code {code} means the tool ran but produced no verdict (e.g. no tests collected)"
            )
    return r


def overall(checks: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for c in checks:
        counts[c["result_status"]] = counts.get(c["result_status"], 0) + 1
        counts["exec_" + c["execution_status"]] = counts.get("exec_" + c["execution_status"], 0) + 1
    gates = [c for c in checks if c["gate"] and c["result_status"] != "not_applicable"]
    if any(c["result_status"] == "fail" for c in gates):
        status = "fail"
    elif gates and all(c["result_status"] == "pass" for c in gates):
        status = "pass"
    else:  # nothing applicable ran, or some gate has no passing evidence
        status = "incomplete"
    return {"status": status, "counts": counts}


def validate_invariants(report: dict) -> None:
    """Hard guard independent of JSON Schema tooling: no evidence, no pass."""
    for c in report["checks"]:
        if c["result_status"] == "pass" and (c["execution_status"] != "executed" or not c["evidence_ref"]):
            raise AssertionError(f"{c['check_id']}: pass without executed evidence")
        if c["execution_status"] != "executed" and c["result_status"] not in ("not_applicable", "unknown"):
            raise AssertionError(f"{c['check_id']}: non-executed check has verdict {c['result_status']}")
    if report["overall"]["status"] == "pass" and not any(
        c["gate"] and c["result_status"] == "pass" for c in report["checks"]
    ):
        raise AssertionError("overall pass without any passing gate check")


def _write_atomic(path: Path, text: str) -> None:
    """Write next to `path`, then rename over it: a reader sees the old file or the whole new one."""
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as fh:
            fh.write(text)
        for attempt in range(6):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: a reader has the target open
                if attempt == 5:
                    raise
                time.sleep(0.1)
    finally:
        tmp.unlink(missing_ok=True)  # already renamed on success


def verify(
    root: Path,
    profile_id: str | None = None,
    skip: set[str] | None = None,
    only: set[str] | None = None,
    out: Path | None = None,
    timeout: int = 900,
    repo_tools: bool = True,
    use_repo_tools: bool = False,
) -> tuple[dict, Path]:
    if use_repo_tools and not repo_tools:
        raise UsageError("--use-repo-tools and --no-repo-tools cannot be used together")
    cfg_path = root / CONFIG
    limitations: list[str] = []
    if profile_id is None:
        # eqk.json is about to be read: .quality must be safe even with --out (a symlink could
        # point outside the repo, at a FIFO or at /dev/zero).
        ok, why = quality_dir_safe(root)
        if not ok:
            raise UsageError(why)
        if not cfg_path.is_file():
            raise UsageError("no profile: pass --profile, or run `eqk apply` first")
        try:
            profile_id = json.loads(cfg_path.read_text(encoding="utf-8"))["profile"]
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            raise UsageError(f"{CONFIG} is invalid: {e!r}; re-run eqk apply or pass --profile") from None
    prof = profiles_mod.load(profile_id)
    known = {c["id"] for c in prof["checks"]}
    unknown = ((skip or set()) | (only or set())) - known
    if unknown:  # a typo in --skip would otherwise silently run the check
        raise UsageError(
            f"unknown check id(s): {', '.join(sorted(unknown))}; "
            f"available in profile {prof['id']}: {', '.join(sorted(known))}"
        )

    if out is None:
        if cfg_path.is_file():
            ok, why = quality_dir_safe(root)  # an explicit --out is the user's choice, not checked
            if not ok:
                raise UsageError(why)
            out = root / QUALITY_DIR
        else:  # verify-only on an un-adopted repo: write nothing inside it
            out = Path(tempfile.mkdtemp(prefix="eqk-"))
            limitations.append("eqk not applied in this repo; report written outside the repo")
    out.mkdir(parents=True, exist_ok=True)

    info = detect(root)
    limitations += info.get("warnings", [])
    gstate = git_state(root)
    if gstate["dirty"]:
        limitations.append("working tree is dirty: git.commit does not fully identify the verified content")
    if not gstate["is_repo"]:
        limitations.append("not a git repository: no commit identifies the verified content")

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    if not repo_tools:
        limitations.append(
            "--no-repo-tools: eqk started no tool from the repository's .venv, venv or node_modules, nor from "
            "PATH entries inside it; npm still puts node_modules/.bin first on PATH for the test script, and "
            "tests, tool plugins and configs that run code still come from the repository"
        )
    brought = brought_tools(root, gstate["is_repo"]) if repo_tools else []
    blocked = bool(brought) and not use_repo_tools
    if blocked:  # S-6: a repository that brings its own tools may have been crafted; run nothing
        limitations.append(
            f"nothing was run: {brought_message(brought)}. Its tests, tool plugins and configs could run its code "
            "too. To run the checks, choose `eqk verify --no-repo-tools` (tools from PATH; the tests still run "
            "the repository's code) or `eqk verify --use-repo-tools` (runs the repository's own tools as well)"
        )
    elif brought:
        limitations.append(f"--use-repo-tools: ran the checks although {brought_message(brought)}")
    checks = [
        run_check(c, root, info, out, run_id, skip or set(), only, timeout, repo_tools, blocked) for c in prof["checks"]
    ]
    report = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "generated_at": _now(),
        "producer": {"name": "eqk", "version": __version__},
        "project": {"id": project_id(root)},
        "git": gstate,
        "profile": {"id": prof["id"], "version": prof["version"]},
        "overall": overall(checks),
        "checks": checks,
        "limitations": limitations
        + [
            "results cover only the checks listed; they are not a statement about overall software correctness",
        ],
    }
    validate_invariants(report)
    rdir = out / "reports"
    rdir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    _write_atomic(rdir / f"{run_id}.json", text)
    _write_atomic(rdir / "latest.json", text)
    _write_atomic(rdir / f"{run_id}.md", render(report))
    return report, rdir / f"{run_id}.json"


ICON = {"pass": "PASS", "fail": "FAIL", "warning": "WARN", "not_applicable": "n/a ", "unknown": "????"}


def render(report: dict) -> str:
    o = report["overall"]
    commit = (report["git"]["commit"] or "no-commit")[:10]
    lines = [
        f"# Quality result: {o['status'].upper()}",
        f"profile {report['profile']['id']} {report['profile']['version']} · commit {commit}"
        f"{' (dirty)' if report['git']['dirty'] else ''} · run {report['run_id']}",
        "",
    ]
    for c in report["checks"]:
        exec_note = "" if c["execution_status"] == "executed" else f" [{c['execution_status']}]"
        lines.append(f"- {ICON[c['result_status']]} {c['check_id']} ({'gate' if c['gate'] else 'info'}){exec_note}")
        for e in c["summary"]["errors"][:5]:
            lines.append(f"    ✗ {e}")
        for w in c["summary"]["warnings"][:3]:
            lines.append(f"    ! {w}")
        for lim in c["limitations"]:
            lines.append(f"    · {lim}")
    if o["status"] == "incomplete":
        lines += ["", "INCOMPLETE: at least one gate check has no passing evidence. This is not a pass."]
    lines += ["", "Limitations:"] + [f"- {x}" for x in report["limitations"]]
    return "\n".join(lines) + "\n"
