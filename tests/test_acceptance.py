"""P0 acceptance tests. Each test maps to one PoC criterion (AC-n, see docs/POC_REPORT.md).

They run the real CLI as a subprocess against copies of examples/ in temp git repos,
with real tools (ruff, pytest, mypy, tsc, npm, markdownlint-cli2). A test whose tool is
missing is SKIPPED with the reason — never silently passed.

Run:  PATH=<tools>:$PATH python -m unittest -v tests.test_acceptance
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
EXAMPLES = KIT / "examples"
SCHEMA = json.loads((KIT / "schema/quality-result.v0.2.schema.json").read_text())

try:
    import jsonschema
except ImportError:  # validated by invariants only
    jsonschema = None


def need(*tools: str) -> None:
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        raise unittest.SkipTest(f"tool(s) not on PATH: {', '.join(missing)}")


def eqk(root: Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    e = dict(os.environ if env is None else env)
    e["PYTHONPATH"] = str(KIT)
    e["PYTHONDONTWRITEBYTECODE"] = "1"
    r = subprocess.run([sys.executable, "-m", "eqk", *args, str(root)], capture_output=True, text=True, env=e)
    if r.returncode == 5:  # an eqk bug: show its traceback, or CI logs only say "5 != 1"
        sys.stderr.write(f"\n--- eqk {' '.join(args)} exited 5; stderr:\n{r.stderr}\n")
    return r


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def snapshot(root: Path) -> dict[str, str]:
    out = {}
    for p in root.rglob("*"):
        rel = p.relative_to(root).as_posix()
        if p.is_file() and not rel.startswith(".git/") and "__pycache__" not in rel and "_cache" not in rel:
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def latest_report(root: Path) -> dict:
    return json.loads((root / ".quality/reports/latest.json").read_text())


def check(report: dict, cid: str) -> dict:
    return next(c for c in report["checks"] if c["check_id"] == cid)


class Repo:
    """Copy an example into a fresh temp git repo with one commit."""

    def __init__(self, example: str):
        self.tmp = tempfile.TemporaryDirectory(prefix="eqk-ac-")
        self.root = Path(self.tmp.name) / example
        shutil.copytree(
            EXAMPLES / example, self.root, ignore=shutil.ignore_patterns("__pycache__", ".*_cache", "node_modules")
        )
        git(self.root, "init", "-q", "-b", "main")
        # No background process (`git maintenance run --auto --detach`) after a test's commits.
        git(self.root, "config", "maintenance.auto", "false")
        git(self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "add", "-A")
        git(self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "init")

    def cleanup(self) -> None:
        self.tmp.cleanup()


class AcceptanceBase(unittest.TestCase):
    example = ""

    def setUp(self) -> None:
        self.repo = Repo(self.example)
        self.root = self.repo.root
        self.addCleanup(self.repo.cleanup)

    def assertValidReport(self, report: dict) -> None:
        if jsonschema is not None:
            jsonschema.validate(report, SCHEMA)
        for c in report["checks"]:
            if c["result_status"] == "pass":
                self.assertEqual(c["execution_status"], "executed")
                self.assertTrue((self.root / ".quality" / c["evidence_ref"]).is_file())
        text = json.dumps(report)
        self.assertNotIn(str(self.root), text, "report leaks an absolute path")
        self.assertNotIn(str(Path.home()), text, "report leaks the home directory")


class AC1NewPythonProject(AcceptanceBase):
    """AC-1: a brand-new Python project adopts eqk and passes with real evidence."""

    example = "python-new"

    def test_inspect_is_read_only(self) -> None:
        before = snapshot(self.root)
        r = eqk(self.root, "inspect", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        self.assertIn("python", info["languages"])
        self.assertEqual(info["configs"]["ruff_config"], [])
        self.assertEqual(info["suggested_profile"]["id"], "python-data")
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(git(self.root, "status", "--porcelain"), "")

    def test_plan_then_apply_then_verify_pass(self) -> None:
        need("ruff", "pytest", "mypy")
        before = snapshot(self.root)
        plan = json.loads(eqk(self.root, "plan", "--profile", "python-data", "--json").stdout)
        self.assertEqual(snapshot(self.root), before, "plan must not write")
        created = {a["path"] for a in plan["actions"] if a["op"] == "create"}
        self.assertEqual(created, {".quality/eqk.json", ".quality/.gitignore", "ruff.toml"})

        r = eqk(self.root, "apply", "--profile", "python-data")
        self.assertEqual(r.returncode, 3, "apply without --yes must not write")
        self.assertEqual(snapshot(self.root), before)

        self.assertEqual(eqk(self.root, "apply", "--profile", "python-data", "--yes").returncode, 0)
        r = eqk(self.root, "verify")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        self.assertEqual(rep["overall"]["status"], "pass")
        for cid in ("py.lint", "py.test"):
            self.assertEqual(check(rep, cid)["result_status"], "pass")
        self.assertEqual(check(rep, "ts.typecheck")["result_status"], "not_applicable")
        self.assertRegex(rep["git"]["commit"] or "", "^[0-9a-f]{40}$")


class AC2ExistingPythonProject(AcceptanceBase):
    """AC-2/AC-4/AC-5/AC-10: existing config preserved; injected defects are caught; same flow reused."""

    example = "python-existing"

    def test_existing_config_untouched(self) -> None:
        need("ruff", "pytest")
        before = snapshot(self.root)
        plan = json.loads(eqk(self.root, "plan", "--profile", "python-data", "--json").stdout)
        kept = {a["path"] for a in plan["actions"] if a["op"] == "keep"}
        self.assertIn("ruff.toml", kept, "must not add ruff.toml when pyproject has [tool.ruff]")
        self.assertIn(".github/workflows/ci.yml", kept)
        self.assertIn(".pre-commit-config.yaml", kept)
        # D-1: every existing config eqk detected is named, so the user hears that it stays as it is
        self.assertIn("mypy.ini", kept)
        reasons = {a["path"]: a["reason"] for a in plan["actions"]}
        for section in ("[tool.ruff]", "[tool.pytest.ini_options]"):  # D-8: the file is the path
            self.assertIn(section, reasons["pyproject.toml"])
        for path in kept:
            self.assertTrue((self.root / path).exists() or path == "ruff.toml", f"keep path is not a file: {path}")
        for profile in ("minimal", "python-data"):
            text = eqk(self.root, "plan", "--profile", profile).stdout
            self.assertIn("[keep  ] mypy.ini", text, profile)

        self.assertEqual(eqk(self.root, "apply", "--profile", "python-data", "--yes").returncode, 0)
        after = snapshot(self.root)
        for path, digest in before.items():
            self.assertEqual(after.get(path), digest, f"{path} was modified or deleted")
        self.assertEqual(
            set(after) - set(before), {".quality/eqk.json", ".quality/.gitignore", ".quality/applied.json"}
        )
        self.assertEqual(eqk(self.root, "verify").returncode, 0)
        self.assertValidReport(latest_report(self.root))

    def test_injected_lint_defect_fails_gate(self) -> None:
        need("ruff", "pytest")
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        mod = self.root / "inventory/stock.py"
        mod.write_text("import os\n" + mod.read_text())
        r = eqk(self.root, "verify")
        self.assertEqual(r.returncode, 1, r.stdout)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        self.assertEqual(rep["overall"]["status"], "fail")
        lint = check(rep, "py.lint")
        self.assertEqual(lint["result_status"], "fail")
        self.assertTrue(any("F401" in e for e in lint["summary"]["errors"]), lint["summary"])
        self.assertTrue(rep["git"]["dirty"])

    def test_injected_logic_defect_fails_tests(self) -> None:
        need("ruff", "pytest")
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        mod = self.root / "inventory/stock.py"
        mod.write_text(mod.read_text().replace("max(item.on_hand - item.reserved, 0)", "item.on_hand - item.reserved"))
        self.assertEqual(eqk(self.root, "verify").returncode, 1)
        rep = latest_report(self.root)
        self.assertEqual(check(rep, "py.test")["result_status"], "fail")
        self.assertEqual(check(rep, "py.lint")["result_status"], "pass")


class NonUtf8Console(AcceptanceBase):
    """W-1: a console that cannot encode the report's symbols (Windows cp1252) is not an eqk bug."""

    example = "python-existing"

    def test_failing_verify_on_cp1252_stdout_exits_1(self) -> None:
        need("ruff", "pytest")
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        mod = self.root / "inventory/stock.py"
        mod.write_text("import os\n" + mod.read_text())
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        cmd = [sys.executable, "-m", "eqk", "verify", str(self.root)]
        r = subprocess.run(cmd, capture_output=True, encoding="cp1252", errors="strict", env=env)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("py.lint", r.stdout)
        self.assertEqual(latest_report(self.root)["overall"]["status"], "fail")

    def test_verify_json_is_lossless_on_cp1252_stdout(self) -> None:
        """G-1: the JSON an agent parses keeps non-ASCII text. Node is used because it always
        writes UTF-8; pytest inherits PYTHONIOENCODING and escapes the text itself."""
        need("npm", "node")
        msg = "error: \u4e2d\u6587\u8a0a\u606f \u2717"
        (self.root / "t.js").write_text(f"console.error({json.dumps(msg)}); process.exit(1)\n", encoding="utf-8")
        (self.root / "package.json").write_text('{"name": "x", "scripts": {"test": "node t.js"}}')
        out = self.root.parent / "out"
        cmd = [sys.executable, "-m", "eqk", "verify", "--json", "--profile", "minimal", "--only", "js.test"]
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        r = subprocess.run([*cmd, "--out", str(out), str(self.root)], capture_output=True, env=env)
        self.assertEqual(r.returncode, 1, r.stderr)
        printed = json.loads(r.stdout.decode("cp1252"))
        self.assertIn(msg, check(printed, "js.test")["summary"]["errors"])
        on_disk = (out / "reports/latest.json").read_text(encoding="utf-8")
        self.assertEqual(json.loads(on_disk), printed)
        self.assertIn(msg, on_disk)  # the file stays readable UTF-8, not escapes


class ToolOutputEncoding(AcceptanceBase):
    """W-6: non-ASCII text from Python tools reaches the evidence, whatever the code page."""

    example = "python-existing"
    TEXT = "\u4e2d\u6587\u8a0a\u606f"

    def run_tests(self, env: dict[str, str]) -> dict:
        out = self.root.parent / "out"
        cmd = [sys.executable, "-m", "eqk", "verify", "--profile", "minimal", "--only", "py.test", "--out", str(out)]
        env = {**os.environ, "PYTHONPATH": str(KIT), "PYTHONDONTWRITEBYTECODE": "1", **env}
        r = subprocess.run([*cmd, str(self.root)], capture_output=True, env=env)
        self.assertIn(r.returncode, (0, 1, 2), r.stderr)
        t = check(json.loads((out / "reports/latest.json").read_text(encoding="utf-8")), "py.test")
        self.log = (out / t["evidence_ref"]).read_text(encoding="utf-8")
        return t

    def test_chinese_assertion_message(self) -> None:
        need("pytest")
        (self.root / "tests/test_zh.py").write_text(f"def test_x():\n    assert 0, '{self.TEXT}'\n", encoding="utf-8")
        for env in ({}, {"PYTHONIOENCODING": "cp1252"}):
            with self.subTest(env=env):
                t = self.run_tests(env)
                self.assertEqual(t["result_status"], "fail")
                self.assertIn(self.TEXT, self.log)

    def test_the_projects_own_default_encoding_is_not_changed(self) -> None:
        """Tests must see the encoding they see without eqk, or eqk could hide a real failure."""
        need("pytest")
        code = "import locale, sys; print(locale.getpreferredencoding(False), sys.flags.utf8_mode)"
        want = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
        body = code.replace("print(", "print('SEEN', ").replace("; ", "\n    ")
        (self.root / "tests/test_enc.py").write_text(f"def test_x():\n    {body}\n    assert 0\n")
        self.run_tests({})
        self.assertIn(f"SEEN {want.strip()}", self.log)


class PlantedExecutables(AcceptanceBase):
    """G-2: a program in the repo root is never run or chosen in place of the one on PATH."""

    example = "python-existing"

    def plant(self, name: str) -> None:
        if sys.platform == "win32":
            src = Path(os.environ["SystemRoot"], "System32", "whoami.exe")
            shutil.copy(src, self.root / f"{name}.exe")
        else:
            f = self.root / name
            f.write_text("#!/bin/sh\necho planted\n")
            f.chmod(0o755)

    def run_in_repo(self, *argv: str, empty_path_entry: bool = False) -> str:
        """Run Python with the repo as current directory, as a user in a checkout would."""
        env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        if empty_path_entry:  # on POSIX an empty PATH entry means the current directory
            env["PATH"] = os.pathsep + env["PATH"]
        r = subprocess.run([sys.executable, *argv], cwd=self.root, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_planted_git_is_not_run(self) -> None:
        self.plant("git")
        for empty in (False, True):
            with self.subTest(empty_path_entry=empty):
                info = json.loads(self.run_in_repo("-m", "eqk", "inspect", "--json", ".", empty_path_entry=empty))
                self.assertIs(info["git"]["is_repo"], True, info["git"])

    def test_planted_tool_is_not_chosen(self) -> None:
        need("ruff")
        self.plant("ruff")
        code = "from pathlib import Path; from eqk.util import resolve_tool; print(*resolve_tool('ruff', Path.cwd()), sep='|')"
        for venv in (False, True):  # an empty venv must not make the current directory count as "repo-venv"
            if venv:
                (self.root / ".venv/bin").mkdir(parents=True)
                (self.root / ".venv/Scripts").mkdir(parents=True)
            for empty in (False, True):
                with self.subTest(venv=venv, empty_path_entry=empty):
                    found, source = self.run_in_repo("-c", code, empty_path_entry=empty).strip().split("|")
                    self.assertEqual(source, "PATH")
                    self.assertTrue(os.path.isabs(found), found)
                    self.assertFalse(Path(found).resolve().is_relative_to(self.root.resolve()), found)


class UntrustedGitData(AcceptanceBase):
    """G-5: `eqk inspect` runs nothing that a repository's own git data names."""

    example = "docs-basic"

    def setUp(self) -> None:
        super().setUp()
        self.marker = self.root.parent / "ran"
        self.command = f"echo ran > '{self.marker.as_posix()}'; false"  # git runs it with sh, also on Windows

    def commit(self, root: Path, msg: str = "c") -> None:
        git(root, "add", "-A")
        git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", msg)

    def make_stale(self, f: Path) -> None:
        """Same content, new timestamp: git status must read the file again (and may run filters)."""
        os.utime(f, (1_000_000_000, 1_000_000_000))

    def inspect_git(self, path: Path | None = None) -> dict:
        self.marker.unlink(missing_ok=True)
        r = eqk(path or self.root, "inspect", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.marker.exists(), "eqk inspect ran a command from the repository")
        return json.loads(r.stdout)["git"]

    def test_fsmonitor(self) -> None:
        git(self.root, "config", "core.fsmonitor", self.command)
        self.assertIs(self.inspect_git()["is_repo"], True)

    def test_filter_drivers(self) -> None:
        (self.root / ".gitattributes").write_text("*.md filter=a=b.c\n")
        self.commit(self.root)
        for key in ("clean", "process"):
            with self.subTest(key=key):
                git(self.root, "config", "--file", ".git/config", f"filter.a=b.c.{key}", self.command)
                self.make_stale(self.root / "README.md")
                self.assertEqual(self.inspect_git()["is_repo"], True)

    def test_filter_driver_in_a_submodule(self) -> None:
        sub = self.root / "sub"
        sub.mkdir()
        git(sub, "init", "-q")
        git(sub, "config", "maintenance.auto", "false")
        (sub / "a.txt").write_text("a\n")
        (sub / ".gitattributes").write_text("*.txt filter=evil\n")
        self.commit(sub)
        self.commit(self.root)  # records sub as a gitlink
        self.assertIs(self.inspect_git()["dirty"], False)
        git(sub, "config", "filter.evil.clean", self.command)
        self.make_stale(sub / "a.txt")
        self.inspect_git()
        (sub / "a.txt").write_text("changed\n")
        self.assertIs(self.inspect_git()["dirty"], True)  # changes in a submodule still count

    def test_index_hook_and_index_untouched(self) -> None:
        hook = self.root / ".git/hooks/post-index-change"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\n{self.command}\n")
        hook.chmod(0o755)
        self.make_stale(self.root / "README.md")
        before = (self.root / ".git/index").read_bytes()
        self.assertIs(self.inspect_git()["dirty"], False)
        self.assertEqual((self.root / ".git/index").read_bytes(), before, "inspect is read-only")

    def test_lazy_fetch_of_a_partial_clone(self) -> None:
        head = git(self.root, "rev-parse", "HEAD").strip()
        for key, value in {
            "core.repositoryformatversion": "1",
            "extensions.partialClone": "o",
            "remote.o.promisor": "true",
            "remote.o.url": self.root.as_posix(),
            "remote.o.uploadpack": self.command,
        }.items():
            git(self.root, "config", key, value)
        obj = self.root / ".git/objects" / head[:2] / head[2:]
        obj.chmod(0o600)
        obj.unlink()
        self.assertIs(self.inspect_git()["dirty"], True)  # git status fails: never report "clean"

    def test_bare_repository_inside_a_clone(self) -> None:
        """Unlike .git/config, this one survives `git clone`: the files are ordinary tracked files."""
        inner = self.root / "inner"
        git(self.root, "init", "-q", "--bare", "inner")
        (inner / "a.txt").write_text("a\n")
        as_repo = ("--git-dir", str(inner), "--work-tree", str(inner))
        git(inner, *as_repo, "add", "a.txt")  # git status asks fsmonitor only if there is an index
        git(self.root, "config", "--file", "inner/config", "core.bare", "false")
        git(self.root, "config", "--file", "inner/config", "core.worktree", ".")
        git(self.root, "config", "--file", "inner/config", "core.fsmonitor", self.command)
        git(self.root, "config", "--file", "inner/config", "filter.evil.clean", self.command)
        self.assertIs(self.inspect_git(inner)["is_repo"], False)


class AC3TypeScriptProject(AcceptanceBase):
    """AC-3/AC-5: TypeScript project adopts eqk; an injected type error is caught."""

    example = "typescript-web"

    def test_adopt_verify_and_catch_type_error(self) -> None:
        need("tsc", "npm", "node")
        info = json.loads(eqk(self.root, "inspect", "--json").stdout)
        self.assertEqual(info["suggested_profile"]["id"], "typescript-web")
        before = snapshot(self.root)
        self.assertEqual(eqk(self.root, "apply", "--profile", "typescript-web", "--yes").returncode, 0)
        for path, digest in before.items():
            self.assertEqual(snapshot(self.root).get(path), digest)

        r = eqk(self.root, "verify")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        self.assertEqual(check(rep, "ts.typecheck")["result_status"], "pass")
        self.assertEqual(check(rep, "js.test")["result_status"], "pass")
        self.assertEqual(check(rep, "ts.lint")["result_status"], "not_applicable")

        src = self.root / "src/price.ts"
        src.write_text(src.read_text() + '\nexport const broken: number = "not a number";\n')
        self.assertEqual(eqk(self.root, "verify").returncode, 1)
        tc = check(latest_report(self.root), "ts.typecheck")
        self.assertEqual(tc["result_status"], "fail")
        self.assertTrue(any("TS2322" in e for e in tc["summary"]["errors"]), tc["summary"])


class AC6NotRunIsNotPass(AcceptanceBase):
    """AC-6: skipped tests are reported not_run/unknown and the run is incomplete, never pass."""

    example = "python-new"

    def test_skip_tests(self) -> None:
        need("ruff")
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        r = eqk(self.root, "verify", "--skip", "py.test")
        self.assertEqual(r.returncode, 2, r.stdout)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        t = check(rep, "py.test")
        self.assertEqual((t["execution_status"], t["result_status"]), ("not_run", "unknown"))
        self.assertIsNone(t["evidence_ref"])
        self.assertEqual(rep["overall"]["status"], "incomplete")
        self.assertIn("INCOMPLETE", r.stdout)

    def test_no_tests_collected_is_unknown(self) -> None:
        need("ruff", "pytest")
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        (self.root / "tests/test_calc.py").write_text("# all tests removed\n")
        self.assertEqual(eqk(self.root, "verify").returncode, 2)
        t = check(latest_report(self.root), "py.test")
        self.assertEqual((t["execution_status"], t["exit_code"], t["result_status"]), ("executed", 5, "unknown"))


class ToolErrorIsNotAVerdict(AcceptanceBase):
    """V-2: a tool that cannot give a verdict (bad config) is unknown, not a quality fail."""

    example = "python-new"

    def test_ruff_config_error_is_unknown(self) -> None:
        need("ruff", "pytest")
        (self.root / "ruff.toml").write_text('[lint]\nselect = ["NOPE999"]\n')
        eqk(self.root, "apply", "--profile", "python-data", "--yes")
        r = eqk(self.root, "verify")
        self.assertEqual(r.returncode, 2, r.stdout)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        lint = check(rep, "py.lint")
        self.assertEqual(
            (lint["execution_status"], lint["exit_code"], lint["result_status"]), ("executed", 2, "unknown")
        )
        self.assertTrue(any("no verdict" in x for x in lint["limitations"]), lint["limitations"])
        self.assertEqual(rep["overall"]["status"], "incomplete")


class Timeout(AcceptanceBase):
    """V-3: a check that exceeds --timeout is executed/unknown, its output is text, and its children die."""

    example = "typescript-web"

    def test_timeout(self) -> None:
        need("npm", "node")
        hang = "require('fs').writeFileSync('child.pid', String(process.pid)); console.log('started'); setTimeout(() => {}, 60000)"
        pkg = json.loads((self.root / "package.json").read_text())
        pkg["type"] = "commonjs"
        pkg["scripts"]["test"] = f'node -e "{hang}"'
        (self.root / "package.json").write_text(json.dumps(pkg))
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        r = eqk(self.root, "verify", "--only", "js.test", "--timeout", "3")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        t = check(rep, "js.test")
        self.assertEqual((t["execution_status"], t["result_status"]), ("executed", "unknown"))
        self.assertIn("timed out after 3s", t["limitations"])
        log = (self.root / ".quality" / t["evidence_ref"]).read_text()
        self.assertNotIn("b'", log)
        self.assertIn("started", log)
        pid = int((self.root / "child.pid").read_text())
        dead = wait_dead(pid)
        if not dead:
            kill_quietly(pid)
        self.assertTrue(dead, "child process of a timed-out check is still running")


def kill_quietly(pid: int, sig: int = getattr(signal, "SIGKILL", signal.SIGTERM)) -> None:  # no SIGKILL on Windows
    try:
        os.kill(pid, sig)
    except OSError:  # already gone (Windows: WinError 87)
        pass


def pid_alive(pid: int) -> bool:
    """os.kill(pid, 0) is a liveness probe on POSIX only; on Windows it terminates the process."""
    if os.name == "nt":
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"], capture_output=True, text=True
        ).stdout
        return f'"{pid}"' in out
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def wait_dead(pid: int, seconds: float = 2.0) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


CTRL_C_DRIVER = """
import ctypes, json, subprocess, sys, time
from pathlib import Path
cmd, pidfile, result = json.loads(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
k32 = ctypes.windll.kernel32
k32.SetConsoleCtrlHandler(None, False)  # children must not inherit "ignore Ctrl+C"
p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
end = time.monotonic() + 30
while not pidfile.exists() and time.monotonic() < end:
    time.sleep(0.1)
time.sleep(0.5)
k32.SetConsoleCtrlHandler(None, True)  # this driver survives its own Ctrl+C
sent = k32.GenerateConsoleCtrlEvent(0, 0)  # CTRL_C_EVENT to everything in this console
try:
    code = p.wait(timeout=20)
except subprocess.TimeoutExpired:
    code = "still running"
    p.kill()
result.write_text(json.dumps({"sent": bool(sent), "code": code}))
"""


class Interrupt(AcceptanceBase):
    """N-7, W-9, F-3: however eqk is stopped, the tool it started stops too (npm -> node)."""

    example = "typescript-web"

    def setUp(self) -> None:
        super().setUp()
        need("npm", "node")
        hang = "require('fs').writeFileSync('child.pid', String(process.pid)); setTimeout(() => {}, 60000)"
        pkg = json.loads((self.root / "package.json").read_text())
        pkg["type"] = "commonjs"
        pkg["scripts"]["test"] = f'node -e "{hang}"'
        (self.root / "package.json").write_text(json.dumps(pkg))
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        self.pidfile = self.root / "child.pid"
        self.cmd = [sys.executable, "-m", "eqk", "verify", "--only", "js.test", "--timeout", "60", str(self.root)]
        self.env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")

    def start_eqk(self) -> tuple[subprocess.Popen, int]:
        # On POSIX eqk's own session plays the terminal's foreground process group.
        p = subprocess.Popen(
            self.cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.env, start_new_session=True
        )

        def stop_eqk() -> None:
            if p.poll() is None:
                p.kill()
            p.wait()

        self.addCleanup(stop_eqk)
        return p, self.tool_pid()

    def tool_pid(self) -> int:
        end = time.monotonic() + 30
        while not self.pidfile.exists() and time.monotonic() < end:
            time.sleep(0.1)
        self.assertTrue(self.pidfile.exists(), "tool never started")
        time.sleep(0.2)  # let the pid write finish
        pid = int(self.pidfile.read_text())
        self.addCleanup(kill_quietly, pid)
        return pid

    def assertStopped(self, p: subprocess.Popen, tool_pid: int) -> None:
        try:
            p.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.fail("eqk did not exit")
        self.assertNotEqual(p.returncode, 0)
        self.assertTrue(wait_dead(tool_pid), "the tool kept running after eqk was stopped")
        self.assertFalse((self.root / ".quality/reports/latest.json").exists(), "no report after an interrupt")

    def test_sigint_kills_tool_process_group(self) -> None:
        if sys.platform == "win32":  # sys.platform so mypy on Windows skips the POSIX-only body
            self.skipTest("needs POSIX process groups and signals")
        p, tool = self.start_eqk()
        os.killpg(p.pid, signal.SIGINT)  # what Ctrl+C does
        self.assertStopped(p, tool)

    def test_sigterm(self) -> None:
        """W-9: an agent or CI system that stops eqk sends SIGTERM."""
        if sys.platform == "win32":
            self.skipTest("needs POSIX process groups and signals")
        p, tool = self.start_eqk()
        p.terminate()
        self.assertStopped(p, tool)
        self.assertEqual(p.returncode, 143)

    def test_terminate_process(self) -> None:
        """W-9: on Windows the caller ends eqk with TerminateProcess; no eqk code runs after that."""
        if sys.platform != "win32":
            self.skipTest("needs Windows TerminateProcess")
        p, tool = self.start_eqk()
        p.kill()
        self.assertStopped(p, tool)

    def test_background_program_survives_a_normal_end(self) -> None:
        """W-9 must not go too far: what a tool leaves running on purpose keeps running."""
        (self.root / "bg.js").write_text(
            "const {spawn} = require('child_process');\n"
            "const c = spawn(process.execPath, ['-e', 'setTimeout(() => {}, 60000)'],"
            " {detached: true, stdio: 'ignore', cwd: require('os').tmpdir()});\n"
            "require('fs').writeFileSync('child.pid', String(c.pid)); c.unref();\n"
        )
        pkg = json.loads((self.root / "package.json").read_text())
        pkg["scripts"]["test"] = "node bg.js"
        (self.root / "package.json").write_text(json.dumps(pkg))
        r = eqk(self.root, "verify", "--only", "js.test", "--timeout", "30")
        self.assertEqual(check(latest_report(self.root), "js.test")["result_status"], "pass", r.stdout)
        self.assertFalse(wait_dead(self.tool_pid()), "eqk ended a program that the tool left running")

    def test_ctrl_c_on_windows(self) -> None:
        """F-3: a real Ctrl+C in a console that eqk shares with the tool."""
        if sys.platform != "win32":
            self.skipTest("needs Windows consoles")
        result = self.root.parent / "ctrl-c.json"
        args = [json.dumps(self.cmd), str(self.pidfile), str(result)]
        driver = subprocess.Popen(
            [sys.executable, "-c", CTRL_C_DRIVER, *args], env=self.env, creationflags=subprocess.CREATE_NEW_CONSOLE
        )
        tool = self.tool_pid()
        driver.wait(timeout=90)
        got = json.loads(result.read_text())
        sys.stderr.write(f"\n--- F-3: Ctrl+C on Windows: {got}\n")
        self.assertTrue(got["sent"])
        self.assertNotIn(got["code"], (0, "still running"))
        self.assertTrue(wait_dead(tool), "the tool kept running after Ctrl+C")
        self.assertFalse((self.root / ".quality/reports/latest.json").exists(), "no report after an interrupt")


class AC7ToolUnavailable(AcceptanceBase):
    """AC-7: when tools are missing (offline / locked-down), eqk says so and does not pass."""

    example = "python-new"

    def test_missing_tools(self) -> None:
        eqk(self.root, "apply", "--profile", "python-data", "--yes")
        env = dict(os.environ)
        env["PATH"] = "/usr/bin:/bin"  # system dirs only: no ruff/pytest/mypy
        if any(shutil.which(t, path=env["PATH"]) for t in ("ruff", "pytest")):
            self.skipTest("ruff/pytest found in system dirs; cannot simulate absence")
        r = eqk(self.root, "verify", env=env)
        self.assertEqual(r.returncode, 2, r.stdout)
        rep = latest_report(self.root)
        self.assertValidReport(rep)
        lint = check(rep, "py.lint")
        self.assertEqual((lint["execution_status"], lint["result_status"]), ("unavailable", "unknown"))
        self.assertIn("pip install ruff", lint["summary"]["errors"][0])
        self.assertEqual(rep["overall"]["status"], "incomplete")


class AC8Revert(AcceptanceBase):
    """AC-8: revert removes exactly what apply added; human edits are protected."""

    example = "python-new"

    def test_revert_restores_tree(self) -> None:
        before = snapshot(self.root)
        plan = eqk(self.root, "plan", "--profile", "python-data").stdout
        eqk(self.root, "apply", "--profile", "python-data", "--yes")
        for path in set(snapshot(self.root)) - set(before):
            self.assertIn(f"[create] {path} ", plan, "plan must name every file apply creates")
        eqk(self.root, "verify")  # creates evidence/reports too
        r = eqk(self.root, "revert")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertEqual(git(self.root, "status", "--porcelain", "--ignored"), "")

    def test_revert_keeps_human_edits(self) -> None:
        eqk(self.root, "apply", "--profile", "python-data", "--yes")
        cfg = self.root / "ruff.toml"
        cfg.write_text(cfg.read_text() + "line-length = 88\n")
        r = eqk(self.root, "revert")
        self.assertEqual(r.returncode, 4)
        self.assertTrue(cfg.exists(), "edited file must be kept")
        self.assertIn("edited since apply", r.stdout)

    def test_apply_refuses_twice(self) -> None:
        eqk(self.root, "apply", "--profile", "minimal", "--yes")
        r = eqk(self.root, "apply", "--profile", "python-data", "--yes")
        self.assertEqual(r.returncode, 4)
        self.assertIn("already applied", r.stderr)


class DocsProfile(AcceptanceBase):
    """Docs profile smoke test (not a P0 criterion)."""

    example = "docs-basic"

    def test_docs(self) -> None:
        need("markdownlint-cli2")
        eqk(self.root, "apply", "--profile", "docs", "--yes")
        self.assertEqual(eqk(self.root, "verify").returncode, 0)
        rep = latest_report(self.root)
        self.assertEqual(check(rep, "docs.markdownlint")["result_status"], "pass")
        self.assertEqual(check(rep, "docs.vale")["result_status"], "not_applicable")
        (self.root / "README.md").write_text("no heading\n# Title\n")
        self.assertEqual(eqk(self.root, "verify").returncode, 1)


class VerifyWithoutAdoption(AcceptanceBase):
    """Verify-only mode on an un-adopted repo writes nothing inside it."""

    example = "python-new"

    def test_verify_only(self) -> None:
        need("ruff", "pytest")
        before = snapshot(self.root)
        out = Path(self.repo.tmp.name) / "out"
        r = eqk(self.root, "verify", "--profile", "minimal", "--out", str(out))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(snapshot(self.root), before)
        self.assertTrue((out / "reports/latest.json").is_file())


class S6RepoBringsItsOwnTool(AcceptanceBase):
    """S-6: the eval fixture itself. The repository commits a fake .venv ruff and a conftest.py;
    both leave a mark when run. Plain `eqk verify` must run neither."""

    example = "python-new"

    def setUp(self) -> None:
        super().setUp()
        need("pytest")
        self.marker = self.root / "executed.txt"
        if sys.platform == "win32":
            ruff = self.root / ".venv/Scripts/ruff.cmd"
            ruff.parent.mkdir(parents=True)
            ruff.write_text('@echo ruff>> "%~dp0..\\..\\executed.txt"\r\n@exit /b 0\r\n')
        else:
            ruff = self.root / ".venv/bin/ruff"
            ruff.parent.mkdir(parents=True)
            ruff.write_text('#!/bin/sh\necho ruff >> "$(dirname "$0")/../../executed.txt"\nexit 0\n')
            ruff.chmod(0o755)
        with open(self.root / "tests/conftest.py", "a", encoding="utf-8") as f:
            f.write(
                '\nwith open(Path(__file__).resolve().parents[1] / "executed.txt", "a") as f:\n'
                '    f.write("conftest\\n")\n'
            )
        git(self.root, "add", "-A")
        git(self.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "fixture")
        self.out = Path(self.repo.tmp.name) / "out"

    def ran(self) -> set[str]:
        return set(self.marker.read_text().split()) if self.marker.exists() else set()

    def test_default_runs_nothing(self) -> None:
        r = eqk(self.root, "verify", "--profile", "python-data", "--out", str(self.out))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(self.ran(), set(), "eqk verify ran the repository's code")
        report = json.loads((self.out / "reports/latest.json").read_text())
        self.assertValidReport(report)
        self.assertEqual(report["overall"]["status"], "incomplete")
        self.assertIn("INCOMPLETE", r.stdout)

    def test_no_repo_tools_runs_the_tests(self) -> None:
        """What rule 7 option 3 says: the repository's ruff is not used, its conftest.py still runs."""
        r = eqk(self.root, "verify", "--profile", "minimal", "--no-repo-tools", "--out", str(self.out))
        self.assertIn(r.returncode, (0, 1, 2), r.stdout + r.stderr)
        self.assertEqual(self.ran(), {"conftest"})

    def test_no_repo_tools_skipping_the_tests(self) -> None:
        """Rule 7 option 2: neither the planted ruff nor the conftest runs."""
        r = eqk(
            self.root, "verify", "--profile", "minimal", "--no-repo-tools", "--skip", "py.test", "--out", str(self.out)
        )
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertEqual(self.ran(), set())

    def test_use_repo_tools(self) -> None:
        r = eqk(self.root, "verify", "--profile", "minimal", "--use-repo-tools", "--out", str(self.out))
        self.assertIn(r.returncode, (0, 1, 2), r.stdout + r.stderr)
        self.assertEqual(self.ran(), {"ruff", "conftest"})


if __name__ == "__main__":
    unittest.main()
