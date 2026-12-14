"""Unit tests for pure logic: verdict aggregation, invariants, redaction, profiles."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

from eqk import adoption, cli, inspection, profiles
from eqk.util import UsageError, _path_re, redact
from eqk import verify as verify_mod
from eqk.verify import overall, validate_invariants

KIT = Path(__file__).resolve().parents[1]


def c(result: str, gate: bool = True, execution: str = "executed", evidence: str | None = "e.log") -> dict:
    return {
        "check_id": "x",
        "gate": gate,
        "execution_status": execution,
        "result_status": result,
        "evidence_ref": evidence if execution == "executed" else None,
    }


class Overall(unittest.TestCase):
    def test_all_gates_pass(self) -> None:
        self.assertEqual(overall([c("pass"), c("warning", gate=False)])["status"], "pass")

    def test_any_gate_fail(self) -> None:
        self.assertEqual(overall([c("pass"), c("fail")])["status"], "fail")

    def test_unavailable_gate_is_incomplete(self) -> None:
        self.assertEqual(overall([c("pass"), c("unknown", execution="unavailable")])["status"], "incomplete")

    def test_nothing_applicable_is_incomplete(self) -> None:
        self.assertEqual(overall([c("not_applicable", execution="not_run")])["status"], "incomplete")

    def test_non_gate_fail_does_not_block(self) -> None:
        self.assertEqual(overall([c("pass"), c("fail", gate=False)])["status"], "pass")

    def test_gate_not_run_is_incomplete(self) -> None:
        self.assertEqual(overall([c("pass"), c("unknown", execution="not_run")])["status"], "incomplete")


class Summary(unittest.TestCase):
    def test_note_and_file_lines_are_not_errors(self) -> None:
        out = verify_mod._summarize("a.py:1:1: F401 unused\nnote: see docs\nfile: x\nFound 1 error.\n")
        self.assertEqual(out, ["a.py:1:1: F401 unused", "Found 1 error."])


class Invariants(unittest.TestCase):
    def rep(self, *checks: dict, status: str = "pass") -> dict:
        return {"checks": list(checks), "overall": {"status": status}}

    def test_pass_without_evidence_rejected(self) -> None:
        with self.assertRaises(AssertionError):
            validate_invariants(self.rep(c("pass", evidence=None)))

    def test_not_run_pass_rejected(self) -> None:
        bad = c("pass")
        bad["execution_status"] = "not_run"
        with self.assertRaises(AssertionError):
            validate_invariants(self.rep(bad))

    def test_not_run_with_verdict_rejected(self) -> None:
        with self.assertRaises(AssertionError):
            validate_invariants(self.rep(c("fail", execution="not_run"), status="fail"))

    def test_overall_pass_without_passing_gate_rejected(self) -> None:
        with self.assertRaises(AssertionError):
            validate_invariants(self.rep(c("not_applicable", execution="not_run"), status="pass"))

    def test_ok(self) -> None:
        validate_invariants(self.rep(c("pass")))


class Redaction(unittest.TestCase):
    def test_paths_and_secrets(self) -> None:
        root = Path("/work/acme-secret-project")
        text = f"{root}/a.py:1: error\nAPI_KEY=abc123 token: zzz\n{Path.home()}/x ghp_{'a' * 30}"
        out = redact(text, root)
        self.assertNotIn(str(root), out)
        self.assertNotIn("abc123", out)
        self.assertNotIn("zzz", out)
        self.assertNotIn("ghp_", out)
        self.assertIn("<repo>/a.py", out)

    def test_bearer_token_redacted(self) -> None:
        out = redact("Authorization: Bearer abc123\nauthorization basic dXNlcjpw", Path("/r"))
        self.assertNotIn("abc123", out)
        self.assertNotIn("dXNlcjpw", out)

    def test_redaction_stays_on_one_line(self) -> None:
        out = redact("invalid token\nsrc/a.py:1:1 E999", Path("/r"))
        self.assertIn("src/a.py:1:1", out)


class TempRepo(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="eqk-unit-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.root = self.base / "repo"
        self.root.mkdir()


class RevertSafety(TempRepo):
    def test_force_never_deletes_outside_repo(self) -> None:
        outside = self.base / "outside.txt"
        outside.write_text("victim\n")
        absolute = self.base / "absolute.txt"
        absolute.write_text("victim\n")
        digest = hashlib.sha256(b"victim\n").hexdigest()
        (self.root / ".quality").mkdir()
        manifest = {
            "created": [
                {"path": "../outside.txt", "sha256": digest},
                {"path": str(absolute), "sha256": digest},
            ]
        }
        (self.root / adoption.MANIFEST).write_text(json.dumps(manifest))
        res = adoption.revert(self.root, force=True)
        self.assertTrue(outside.exists())
        self.assertTrue(absolute.exists())
        self.assertEqual(res["removed"], [])
        self.assertEqual({k["path"] for k in res["kept"]}, {"../outside.txt", str(absolute)})
        self.assertFalse(res["complete"])


class RevertPreexistingDirs(TempRepo):
    def test_preexisting_quality_subdirs_survive_revert(self) -> None:
        keep = self.root / ".quality/reports/keep.txt"
        keep.parent.mkdir(parents=True)
        keep.write_text("mine\n")
        adoption.apply(self.root, "minimal")
        (self.root / ".quality/evidence").mkdir()  # created after apply: eqk's, removed
        res = adoption.revert(self.root)
        self.assertTrue(res["complete"])
        self.assertTrue(keep.exists())
        self.assertFalse((self.root / ".quality/evidence").exists())


class ApplyPartialFailure(TempRepo):
    def test_manifest_written_when_apply_fails_midway(self) -> None:
        """A-1: the second file's exclusive-create fails; the first file stays revertible."""
        calls = {"x": 0}

        def flaky_open(file, mode="r", *args, **kwargs):  # type: ignore[no-untyped-def]
            if "x" in mode:
                calls["x"] += 1
                if calls["x"] == 2:
                    raise OSError("disk full")
            return open(file, mode, *args, **kwargs)

        with mock.patch("eqk.adoption.open", side_effect=flaky_open, create=True):
            with self.assertRaises(UsageError):
                adoption.apply(self.root, "minimal")
        manifest = json.loads((self.root / adoption.MANIFEST).read_text())
        self.assertEqual(len(manifest["created"]), 1)
        first = self.root / manifest["created"][0]["path"]
        self.assertTrue(first.exists())
        adoption.revert(self.root)
        self.assertFalse(first.exists())

    def fail_write_midway(self) -> str:
        """open('x') succeeds, half the content is written, then the write fails. Returns the path."""

        class FailingWrite:
            def __init__(self, fh):  # type: ignore[no-untyped-def]
                self.fh = fh

            def __enter__(self):  # type: ignore[no-untyped-def]
                return self

            def __exit__(self, *exc):  # type: ignore[no-untyped-def]
                self.fh.close()
                return False

            def write(self, data: str) -> int:
                self.fh.write(data[: len(data) // 2])
                raise OSError("disk full")

        def failing_open(file, mode="r", *args, **kwargs):  # type: ignore[no-untyped-def]
            fh = open(file, mode, *args, **kwargs)
            return FailingWrite(fh) if "x" in mode else fh

        with mock.patch("eqk.adoption.open", side_effect=failing_open, create=True):
            with self.assertRaises(UsageError):
                adoption.apply(self.root, "minimal")
        manifest = json.loads((self.root / adoption.MANIFEST).read_text())
        self.assertEqual(len(manifest["created"]), 1)
        rel = manifest["created"][0]["path"]
        self.assertTrue((self.root / rel).exists())
        return rel

    def test_file_failing_after_create_is_recorded_and_removed(self) -> None:
        """N-3 + R-2: the half-written file is in the manifest; revert removes it (provably untouched)."""
        before = tree(self.root)
        rel = self.fail_write_midway()
        res = adoption.revert(self.root)
        self.assertTrue(res["complete"], res)
        self.assertEqual(res["removed"], [rel])
        self.assertEqual(tree(self.root), before)

    def test_partial_file_changed_since_is_kept(self) -> None:
        """R-2: something was added to the partial file after the failed apply: keep it."""
        rel = self.fail_write_midway()
        with open(self.root / rel, "a", encoding="utf-8") as fh:
            fh.write("# mine\n")
        res = adoption.revert(self.root)
        self.assertFalse(res["complete"])
        self.assertEqual([k["path"] for k in res["kept"]], [rel])
        self.assertIn("partially written by a failed apply", res["kept"][0]["reason"])

    def test_reapply_after_failed_apply_says_clean_up(self) -> None:
        """R-2: apply after a failed apply points at revert, not at 'already applied'."""
        self.fail_write_midway()
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main(["apply", "--profile", "minimal", "--yes", str(self.root)])
        self.assertEqual(code, 4)
        self.assertIn("a previous apply failed partway", err.getvalue())

    def run_cli(self, *args: str) -> int:
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main([*args, str(self.root)])
        self.stderr = err.getvalue()
        return code

    def test_exclusive_create_failure_is_explained_and_revertible(self) -> None:
        """F-1: open('x') itself fails, so no entry is incomplete; the manifest says 'failed'."""

        def denied_open(file, mode="r", *args, **kwargs):  # type: ignore[no-untyped-def]
            if "x" in mode:
                raise PermissionError(13, "denied")
            return open(file, mode, *args, **kwargs)

        before = tree(self.root)
        with mock.patch("eqk.adoption.open", side_effect=denied_open, create=True):
            self.assertEqual(self.run_cli("apply", "--profile", "minimal", "--yes"), 4, self.stderr)
        self.assertIn("could not create .quality/eqk.json", self.stderr)
        self.assertIn("run `eqk revert`", self.stderr)
        self.assertEqual(self.run_cli("apply", "--profile", "minimal", "--yes"), 4, self.stderr)
        self.assertIn("a previous apply failed partway", self.stderr)
        self.assertTrue(adoption.revert(self.root)["complete"])
        self.assertEqual(tree(self.root), before)
        self.assertFalse((self.root / ".quality").exists())

    def test_eqk_bug_during_apply_stays_an_internal_error(self) -> None:
        """F-1: only OSError becomes a usage error; the manifest is still marked failed."""
        with mock.patch("eqk.adoption.hashlib.sha256", side_effect=KeyError("bug")):
            self.assertEqual(self.run_cli("apply", "--profile", "minimal", "--yes"), 5, self.stderr)
        self.assertIs(json.loads((self.root / adoption.MANIFEST).read_text())["failed"], True)

    def test_read_only_repository(self) -> None:
        """F-1: the manifest cannot be written either; do not send the user to `eqk revert`."""
        if sys.platform == "win32" or os.geteuid() == 0:  # sys.platform so mypy on Windows narrows
            self.skipTest("needs POSIX permissions and a non-root user")
        self.root.chmod(0o500)
        self.addCleanup(self.root.chmod, 0o700)
        self.assertEqual(self.run_cli("apply", "--profile", "minimal", "--yes"), 4, self.stderr)
        self.assertIn("nothing was created", self.stderr)
        self.assertNotIn("eqk revert", self.stderr)

    def test_recorded_hash_matches_written_bytes_for_every_template(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        (self.root / "README.md").write_text("# x\n")
        seen = set()
        for pid in profiles.list_ids():
            res = adoption.apply(self.root, pid)
            for item in res["manifest"]["created"]:
                seen.add(item["path"])
                written = (self.root / item["path"]).read_bytes()
                self.assertEqual(item["sha256"], hashlib.sha256(written).hexdigest(), (pid, item))
            self.assertTrue(adoption.revert(self.root)["complete"])
        self.assertTrue({".quality/eqk.json", ".quality/.gitignore", "ruff.toml", ".markdownlint.jsonc"} <= seen, seen)


class CliInternalError(TempRepo):
    def test_internal_error_exits_5(self) -> None:
        (self.root / "README.md").write_text("# x\n")
        with mock.patch("eqk.verify.validate_invariants", side_effect=AssertionError("boom")), mock.patch("sys.stderr"):
            code = cli.main(["verify", "--profile", "minimal", "--out", str(self.base / "out"), str(self.root)])
        self.assertEqual(code, 5)


class StateVsInternalErrors(TempRepo):
    """N-6: bad user state -> exit 4; an eqk bug (e.g. KeyError) -> exit 5."""

    def run_cli(self, *args: str) -> int:
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main([*args, str(self.root)])
        self.stderr = err.getvalue()
        return code

    def write_cfg(self, text: str) -> None:
        (self.root / ".quality").mkdir(exist_ok=True)
        (self.root / adoption.CONFIG).write_text(text)

    def test_profile_bug_keyerror_exits_5(self) -> None:
        broken = {"id": "minimal", "version": "0", "checks": [{"id": "x.noargs", "tool": "python3", "gate": True}]}
        with mock.patch("eqk.profiles.load", return_value=broken):
            code = self.run_cli("verify", "--profile", "minimal", "--out", str(self.base / "out"))
        self.assertEqual(code, 5, self.stderr)

    def test_config_unknown_profile_exits_4(self) -> None:
        self.write_cfg('{"profile": "nope"}')
        self.assertEqual(self.run_cli("verify"), 4, self.stderr)
        self.assertIn("unknown profile", self.stderr)

    def test_config_invalid_json_exits_4(self) -> None:
        self.write_cfg("{not json")
        self.assertEqual(self.run_cli("verify"), 4, self.stderr)
        self.assertIn("eqk.json is invalid", self.stderr)

    def test_config_without_profile_key_exits_4(self) -> None:
        self.write_cfg("{}")
        self.assertEqual(self.run_cli("verify"), 4, self.stderr)
        self.assertIn("eqk.json is invalid", self.stderr)

    def test_runtime_error_subclasses_from_eqk_bugs_exit_5(self) -> None:
        """R-7: RecursionError / a plain RuntimeError raised by Python are eqk bugs, not usage errors."""
        for exc in (
            RecursionError("maximum recursion depth exceeded"),
            RuntimeError("dictionary changed size during iteration"),
        ):
            with self.subTest(exc=type(exc).__name__), mock.patch("eqk.verify.detect", side_effect=exc):
                code = self.run_cli("verify", "--profile", "minimal", "--out", str(self.base / "out"))
                self.assertEqual(code, 5, self.stderr)

    def test_no_bare_runtime_error_raised_in_eqk(self) -> None:
        """R-7: deliberate usage/state errors raise UsageError, so exit 4 never hides an eqk bug."""
        for src in sorted((KIT / "eqk").glob("*.py")):
            self.assertEqual(src.read_text(encoding="utf-8").count("raise RuntimeError("), 0, src.name)

    def test_invalid_manifest_exits_4(self) -> None:
        for text in (
            "{not json",
            "{}",
            # R-10: wrong types are a state error too, not an internal error (exit 5) or a no-op
            '{"created": [{"path": 5, "sha256": "x"}]}',
            '{"created": {}}',
            '{"created": [{"path": "a.txt", "sha256": null}]}',
            '{"created": [{"path": "a.txt", "sha256": "x", "complete": false, "expected": 5}]}',
            '{"created": ["a.txt"]}',
            '{"created": [], "preexisting_dirs": 5}',
            '{"created": [], "failed": "yes"}',
        ):
            (self.root / ".quality").mkdir(exist_ok=True)
            (self.root / adoption.MANIFEST).write_text(text)
            with self.subTest(manifest=text):
                self.assertEqual(self.run_cli("revert"), 4, self.stderr)
                self.assertIn("applied.json is invalid", self.stderr)


class UnsupportedPython(unittest.TestCase):
    """P-2: `python -m eqk` on an unsupported Python stops at once with exit 4 and says why."""

    def run_as(self, version: tuple) -> subprocess.CompletedProcess:
        code = (
            "import sys, runpy\n"
            f"sys.version_info = {version!r}\n"
            "sys.argv = ['eqk', '--version']\n"
            "runpy.run_module('eqk', run_name='__main__')\n"
        )
        env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=30)

    def test_old_python_exits_4_with_message(self) -> None:
        r = self.run_as((3, 10, 0, "final", 0))
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("eqk needs Python 3.11 or newer (this is 3.10)", r.stderr)

    def test_supported_python_runs(self) -> None:
        r = self.run_as((3, 11, 0, "final", 0))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("eqk ", r.stdout)


class ImportsFromCurrentDirectory(TempRepo):
    """G-6: starting eqk inside a repository does not import the repository's files."""

    # What eqk itself imports, without the modules that Python's -m machinery imports before eqk
    # starts (importlib, types, warnings; on 3.11 also functools). Only -P or the installed `eqk`
    # command protects against those: see the second test.
    EQK_IMPORTS = frozenset(
        "argparse configparser datetime difflib fnmatch hashlib json re secrets shutil "
        "signal subprocess tempfile tomllib traceback typing".split()
    )

    def inspect_here(self, *flags: str, planted: frozenset[str]) -> None:
        marker = self.base / "imported"
        for name in planted:
            (self.root / f"{name}.py").write_text(f"open({str(marker)!r}, 'a').write({name!r} + ' ')\n")
        env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        cmd = [sys.executable, *flags, "-m", "eqk", "inspect", "."]
        r = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True, env=env, timeout=60)
        self.assertFalse(marker.exists(), marker.read_text() if marker.exists() else "")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_python_m_does_not_import_what_eqk_needs_from_the_repo(self) -> None:
        self.inspect_here(planted=self.EQK_IMPORTS)

    def test_safe_path_flag_protects_against_every_name(self) -> None:
        self.inspect_here("-P", planted=sys.stdlib_module_names | {"eqk"})


class ArgparseExitCodes(unittest.TestCase):
    """N-1: bad command-line arguments exit 4, never 2 ("incomplete")."""

    def exit_code(self, *argv: str) -> object:
        with mock.patch("sys.stdout", new_callable=io.StringIO), mock.patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit) as cm:
                cli.main(list(argv))
        return cm.exception.code

    def test_usage_errors_exit_4(self) -> None:
        self.assertEqual(self.exit_code("verify", "--profile", "nope", "."), 4)
        self.assertEqual(self.exit_code("verify", "--no-such-flag", "."), 4)
        self.assertEqual(self.exit_code(), 4)

    def test_help_and_version_exit_0(self) -> None:
        self.assertIn(self.exit_code("--help"), (0, None))
        self.assertIn(self.exit_code("--version"), (0, None))
        self.assertIn(self.exit_code("verify", "--help"), (0, None))


class UnknownCheckIds(TempRepo):
    def test_unknown_skip_or_only_is_usage_error(self) -> None:
        out = self.base / "out"
        for flag in ("--skip", "--only"):
            with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                code = cli.main(["verify", "--profile", "minimal", flag, "py.tests", "--out", str(out), str(self.root)])
            self.assertEqual(code, 4, flag)
            self.assertIn("py.tests", err.getvalue())
            self.assertIn("py.test", err.getvalue().split("available", 1)[1])
        self.assertFalse(out.exists(), "nothing should run or be written")


class Detect(TempRepo):
    def test_non_utf8_ini_does_not_crash(self) -> None:
        (self.root / "setup.cfg").write_bytes(b"[mypy]\n# \xa4\xa4\n")
        (self.root / "tox.ini").write_bytes(b"[pytest]\n# \xa4\xa4\n")
        info = inspection.detect(self.root)
        self.assertEqual(info["configs"]["mypy_config"], [])


class DetectWarnings(TempRepo):
    def test_broken_configs_warn_outside_configs(self) -> None:
        (self.root / "pyproject.toml").write_text("[tool.ruff\n")
        (self.root / "package.json").write_text("{not json")
        info = inspection.detect(self.root)
        self.assertNotIn("warnings", info["configs"])
        joined = " ".join(info["warnings"])
        self.assertIn("pyproject.toml", joined)
        self.assertIn("package.json", joined)
        self.assertIn("Warnings:", inspection.render(inspection.inspect_repo(self.root)))
        plan = adoption.build_plan(self.root, "minimal")
        self.assertTrue(any("package.json" in w for w in plan["warnings"]))

    def test_no_warnings_key_is_empty_list(self) -> None:
        self.assertEqual(inspection.detect(self.root)["warnings"], [])


class FileScanCap(TempRepo):
    def test_truncated_scan_warns_and_reaches_report(self) -> None:
        for i in range(5):
            (self.root / f"n{i}.txt").write_text("x\n")
        with mock.patch("eqk.util.MAX_FILES", 3):
            info = inspection.detect(self.root)
            self.assertTrue(any("file scan stopped at 3 files" in w for w in info["warnings"]), info["warnings"])
            report, _ = verify_mod.verify(self.root, "minimal", out=self.base / "out")
        self.assertTrue(any("file scan stopped" in x for x in report["limitations"]), report["limitations"])


def symlink_or_skip(tc: unittest.TestCase, target: Path, link: Path) -> None:
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError) as e:
        tc.skipTest(f"symlinks unavailable: {e}")


def tree(path: Path) -> dict[str, bytes]:
    return {p.relative_to(path).as_posix(): p.read_bytes() if p.is_file() else b"<dir>" for p in path.rglob("*")}


class QualityDirVictim(TempRepo):
    """A directory outside the repo that a link in .quality could make eqk damage."""

    def victim(self) -> Path:
        v = self.base / "victim"
        (v / "evidence").mkdir(parents=True)
        (v / "evidence/data.txt").write_text("precious\n")
        (v / "applied.json").write_text('{"created": []}')
        return v

    def run_cli(self, *args: str) -> int:
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            code = cli.main([*args, str(self.root)])
        self.stderr = err.getvalue()
        return code


class QualityDirSymlinks(QualityDirVictim):
    """N-2: eqk never writes or deletes through a symlink in .quality."""

    def test_revert_refuses_symlinked_quality_dir(self) -> None:
        v = self.victim()
        symlink_or_skip(self, Path("../victim"), self.root / ".quality")
        before = tree(v)
        self.assertEqual(self.run_cli("revert"), 4, self.stderr)
        self.assertEqual(tree(v), before)

    def test_apply_refuses_symlinked_quality_dir(self) -> None:
        v = self.base / "victim"
        v.mkdir()
        symlink_or_skip(self, Path("../victim"), self.root / ".quality")
        self.assertEqual(self.run_cli("apply", "--profile", "minimal", "--yes"), 4, self.stderr)
        self.assertEqual(list(v.iterdir()), [])

    def test_verify_refuses_symlinked_report(self) -> None:
        adoption.apply(self.root, "minimal")
        target = self.base / "somefile"
        target.write_text("mine\n")
        (self.root / ".quality/reports").mkdir()
        symlink_or_skip(self, target, self.root / ".quality/reports/latest.json")
        self.assertEqual(self.run_cli("verify"), 4, self.stderr)
        self.assertEqual(target.read_text(), "mine\n")

    def test_normal_adopted_repo_is_safe(self) -> None:
        self.assertTrue(adoption.quality_dir_safe(self.root)[0])  # no .quality yet
        adoption.apply(self.root, "minimal")
        ok, why = adoption.quality_dir_safe(self.root)
        self.assertTrue(ok, why)


class PlanKeepPaths(TempRepo):
    """D-8: a keep action's path is a file; sections go in the reason, script text nowhere."""

    def test_sections_and_scripts(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        (self.root / "pyproject.toml").write_text("[tool.ruff]\n[tool.mypy]\n")
        (self.root / "setup.cfg").write_text("[tool:pytest]\n")
        (self.root / "package.json").write_text(json.dumps({"scripts": {"test": "echo MARKER"}}))
        actions = adoption.build_plan(self.root, "python-data")["actions"]
        keep = {a["path"]: a["reason"] for a in actions if a["op"] == "keep"}
        self.assertEqual(len([a for a in actions if a["path"] == "pyproject.toml"]), 1)
        self.assertIn("ruff config ([tool.ruff]), mypy config ([tool.mypy])", keep["pyproject.toml"])
        self.assertIn("[tool:pytest]", keep["setup.cfg"])
        self.assertIn("npm test script (scripts.test)", keep["package.json"])
        self.assertNotIn("MARKER", json.dumps(actions))


class ForgedManifest(TempRepo):
    """G-8: applied.json may come from a crafted repo; it must not make revert delete the user's files."""

    def forge(self, rel: str) -> None:
        digest = hashlib.sha256((self.root / rel).read_bytes()).hexdigest()
        (self.root / ".quality").mkdir(exist_ok=True)
        entry = {"path": rel, "sha256": digest, "complete": True}
        (self.root / adoption.MANIFEST).write_text(json.dumps({"created": [entry]}))

    def test_a_file_eqk_never_creates_is_kept(self) -> None:
        (self.root / "src").mkdir()
        (self.root / "src/main.py").write_text("x = 1\n")
        for rel in ("src/main.py", "src/../src/main.py"):
            self.forge(rel)
            for force in (False, True):
                with self.subTest(rel=rel, force=force):
                    res = adoption.revert(self.root, force=force)
                    self.assertTrue((self.root / "src/main.py").exists())
                    self.assertEqual((res["removed"], res["complete"]), ([], False))
                    self.assertIn("not a file eqk creates", res["kept"][0]["reason"])

    def test_the_users_own_config_is_kept(self) -> None:
        """The path is one eqk can create, but the content is not eqk's."""
        (self.root / "ruff.toml").write_text("line-length = 88\n")
        self.forge("ruff.toml")
        res = adoption.revert(self.root)
        self.assertTrue((self.root / "ruff.toml").exists())
        self.assertIn("--force", res["kept"][0]["reason"])

    def test_force_is_not_suggested_without_a_warning(self) -> None:
        """G-8: --force does delete a config the record names, so the message must say to look first."""
        (self.root / "ruff.toml").write_text("line-length = 88\n")
        self.forge("ruff.toml")
        self.assertIn("check it first", adoption.revert(self.root)["kept"][0]["reason"])

    def test_a_foreign_eqk_json_is_kept(self) -> None:
        """G-9: a matching hash in the record does not make a file eqk's."""
        cfg = self.root / adoption.CONFIG
        cfg.parent.mkdir()
        for text in ("my own notes\n", '{"profile": "minimal", "mine": 1}\n'):
            with self.subTest(text=text):
                cfg.write_text(text)
                self.forge(adoption.CONFIG)
                self.assertFalse(adoption.revert(self.root)["complete"])
                self.assertEqual(cfg.read_text(), text)

    def test_foreign_files_among_the_run_outputs_are_kept(self) -> None:
        """G-9: evidence/ and reports/ are not deleted wholesale because the record does not list them."""
        run = "20261204T065324Z-0a1b2c"
        mine = [".quality/evidence/mine.txt", f".quality/evidence/{run}/notes.txt", ".quality/reports/mine.json"]
        outputs = [f".quality/evidence/{run}/py.lint.log", f".quality/reports/{run}.json", f".quality/reports/{run}.md"]
        outputs += [".quality/reports/latest.json", ".quality/cache/ruff/x"]
        adoption.apply(self.root, "minimal")
        for rel in mine + outputs:
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("x\n")
        res = adoption.revert(self.root)
        self.assertEqual([r for r in mine if not (self.root / r).exists()], [])
        self.assertEqual([r for r in outputs if (self.root / r).exists()], [])
        self.assertEqual({k["path"] for k in res["kept"]}, set(mine))
        self.assertTrue(res["complete"], "everything of eqk's is gone")
        self.assertFalse((self.root / adoption.MANIFEST).exists())

    def test_every_profile_can_still_be_reverted(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        (self.root / "a.md").write_text("# A\n")
        before = tree(self.root)
        for pid in profiles.list_ids():
            with self.subTest(profile=pid):
                adoption.apply(self.root, pid)
                res = adoption.revert(self.root)
                self.assertTrue(res["complete"], res)
                self.assertEqual(tree(self.root), before)


class RevertWithLinks(TempRepo):
    """R-12: revert cleans up inside the repo, never follows a link, and lists what is left."""

    def setUp(self) -> None:
        super().setUp()
        (self.root / "a.py").write_text("x = 1\n")
        self.before = tree(self.root)
        adoption.apply(self.root, "python-data")
        self.outside = self.base / "outside"

    def link(self, target: Path, link: Path) -> None:
        if sys.platform == "win32":  # a junction: needs no privilege
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)
        else:
            os.symlink(os.path.relpath(target, link.parent), link)

    def run_revert(self, *args: str) -> int:
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                code = cli.main(["revert", *args, str(self.root)])
        self.output = out.getvalue() + err.getvalue()
        return code

    def link_inside(self) -> None:
        self.outside.mkdir()
        (self.outside / "keep.txt").write_text("precious\n")
        (self.root / ".quality/cache/sub").mkdir(parents=True)
        (self.root / ".quality/cache/sub/x.json").write_text("{}")
        self.link(self.outside, self.root / ".quality/cache/link")

    def link_quality(self) -> None:
        os.rename(self.root / ".quality", self.outside)
        (self.outside / "keep-me.txt").write_text("precious\n")
        self.link(self.outside, self.root / ".quality")

    def test_link_inside_quality(self) -> None:
        self.link_inside()
        victim = tree(self.outside)
        self.assertEqual(self.run_revert(), 4, self.output)
        self.assertFalse((self.root / "ruff.toml").exists())
        self.assertFalse((self.root / ".quality/cache/sub").exists())
        self.assertTrue(os.path.lexists(self.root / ".quality/cache/link"))
        self.assertTrue((self.root / adoption.MANIFEST).is_file(), "revert must be repeatable")
        for text in (".quality/cache/link", "outside", "--remove-links"):
            self.assertIn(text, self.output)
        self.assertEqual(self.run_revert("--remove-links"), 0, self.output)
        self.assertEqual(tree(self.root), self.before)
        self.assertEqual(tree(self.outside), victim)

    def test_quality_itself_is_a_link(self) -> None:
        self.link_quality()
        victim = tree(self.outside)
        self.assertEqual(self.run_revert(), 4, self.output)
        self.assertFalse((self.root / "ruff.toml").exists())
        self.assertTrue(os.path.lexists(self.root / ".quality"))
        for name in ("eqk.json", ".gitignore", "applied.json"):
            self.assertIn(str((self.outside / name).resolve()), self.output)
        self.assertNotIn("keep-me.txt", self.output, "only recorded files are listed")
        self.assertEqual(self.run_revert("--remove-links"), 0, self.output)
        self.assertIn(str((self.outside / "eqk.json").resolve()), self.output, "what stays outside is still listed")
        self.assertEqual(tree(self.root), self.before)
        self.assertEqual(tree(self.outside), victim)

    def test_force_does_not_follow_or_remove_links(self) -> None:
        self.link_quality()
        victim = tree(self.outside)
        self.assertEqual(self.run_revert("--force"), 4, self.output)
        self.assertTrue(os.path.lexists(self.root / ".quality"))
        self.assertEqual(tree(self.outside), victim)

    def test_links_stay_while_an_edited_file_is_kept(self) -> None:
        """Without the link the record is out of reach, and the edited file could not be reverted."""
        self.link_quality()
        (self.root / "ruff.toml").write_text("mine = 1\n")
        self.assertEqual(self.run_revert("--remove-links"), 4, self.output)
        self.assertIn("links were not removed", self.output)
        self.assertTrue(os.path.lexists(self.root / ".quality"))
        self.assertTrue((self.root / "ruff.toml").exists())

    def test_remove_links_is_offered_only_when_it_can_work(self) -> None:
        """R-16"""
        self.link_quality()
        (self.root / "ruff.toml").write_text("mine = 1\n")
        self.assertEqual(self.run_revert(), 4, self.output)
        self.assertIn(
            "first deal with the edited or locked files listed above, then eqk revert --remove-links", self.output
        )
        (self.root / "ruff.toml").unlink()
        self.assertEqual(self.run_revert(), 4, self.output)
        self.assertIn("not what it points to: eqk revert --remove-links\n", self.output)

    def test_link_without_a_record(self) -> None:
        self.link_quality()
        (self.outside / "applied.json").unlink()
        self.assertEqual(self.run_revert("--remove-links"), 4, self.output)
        self.assertIn("link", self.output)
        self.assertTrue(os.path.lexists(self.root / ".quality"))

    def test_an_invalid_record_behind_a_link_is_never_printed(self) -> None:
        """G-10: the message may end up in a chat or a CI log."""
        self.link_quality()
        for data in (
            b"MARKER\n\xff",
            b"MARKER",
            b'{"created": [{"path": ["MARKER"], "sha256": "x"}]}',
            b'{"MARKER": 1}',
        ):
            with self.subTest(data=data):
                (self.outside / "applied.json").write_bytes(data)
                self.assertEqual(self.run_revert(), 4, self.output)
                self.assertIn("applied.json is invalid", self.output)
                self.assertNotIn("MARKER", self.output)

    def test_a_record_that_is_itself_a_link_is_not_read(self) -> None:
        """G-10, and R-13: nothing is removed, so there is no half-done state without a record."""
        record = self.base / "record.json"
        os.rename(self.root / adoption.MANIFEST, record)
        symlink_or_skip(self, record, self.root / adoption.MANIFEST)
        before = tree(self.root)
        for args in ([], ["--remove-links"], ["--force"]):
            with self.subTest(args=args), mock.patch("eqk.adoption.json.loads", side_effect=AssertionError("read")):
                self.assertEqual(self.run_revert(*args), 4, self.output)
                self.assertEqual(tree(self.root), before)

    def test_remove_links_can_be_repeated_after_a_locked_file(self) -> None:
        """R-13"""
        if sys.platform != "win32" and os.geteuid() == 0:
            self.skipTest("needs POSIX permissions and a non-root user")
        self.link_inside()
        sub = self.root / ".quality/cache/sub"
        with open(sub / "x.json", "rb") if sys.platform == "win32" else contextlib.nullcontext():
            if sys.platform != "win32":
                sub.chmod(0o500)
            self.assertEqual(self.run_revert("--remove-links"), 4, self.output)
        if sys.platform != "win32":
            sub.chmod(0o700)
        self.assertEqual(self.run_revert("--remove-links"), 0, self.output)
        self.assertEqual(tree(self.root), self.before)

    def test_a_forged_entry_does_not_block_remove_links(self) -> None:
        """R-14"""
        self.link_quality()
        record = self.outside / "applied.json"
        manifest = json.loads(record.read_text())
        manifest["created"].append({"path": "a.py", "sha256": "0"})
        record.write_text(json.dumps(manifest))
        victim = tree(self.outside)
        self.assertEqual(self.run_revert(), 4, self.output)
        self.assertNotIn("delete its entry", self.output, "the record is behind the link")
        self.assertEqual(self.run_revert("--remove-links"), 4, self.output)  # 4: the record named a foreign file
        self.assertEqual(tree(self.root), self.before)
        self.assertEqual(tree(self.outside), victim)

    def test_created_file_replaced_by_a_link(self) -> None:
        own = self.root / "own.toml"
        os.rename(self.root / "ruff.toml", own)
        symlink_or_skip(self, own, self.root / "ruff.toml")
        self.assertEqual(self.run_revert("--force"), 4, self.output)
        self.assertTrue(own.exists())
        self.assertTrue(os.path.lexists(self.root / "ruff.toml"))


def fake_ruff(root: Path, marker: Path | None = None, python: str | None = None) -> Path:
    """A repository's own .venv ruff that exits 0 (and writes marker): a script on POSIX, .cmd on Windows.

    python: on POSIX, the interpreter for a Python script instead of a shell script.
    """
    if sys.platform == "win32":
        tool = root / ".venv/Scripts/ruff.cmd"
        tool.parent.mkdir(parents=True)
        tool.write_text((f'@echo ran>> "{marker}"\r\n' if marker else "") + "@exit /b 0\r\n")
        return tool
    tool = root / ".venv/bin/ruff"
    tool.parent.mkdir(parents=True)
    if python:
        tool.write_text(f"#!{python}\nimport sys\nsys.exit(0)\n")
    else:
        tool.write_text("#!/bin/sh\n" + (f"echo ran >> '{marker}'\n" if marker else "") + "exit 0\n")
    tool.chmod(0o755)
    return tool


class ToolPython(TempRepo):
    """G-4: the report says which Python a Python tool ran on."""

    VERSION = ".".join(map(str, sys.version_info[:3]))

    def tool(self, text: bytes, name: str = "tool") -> str:
        exe = self.base / name
        exe.write_bytes(text)
        exe.chmod(0o755)
        return str(exe)

    def test_shebang_forms(self) -> None:
        py = sys.executable.encode()
        self.assertEqual(verify_mod._tool_python(self.tool(b"#!" + py + b"\nimport x\n"), self.root), self.VERSION)
        wrapper = b"#!/bin/sh\n'''exec' \"" + py + b'" "$0" "$@"\n\' \'\'\'\nimport x\n'
        self.assertEqual(verify_mod._tool_python(self.tool(wrapper), self.root), self.VERSION)
        self.assertIsNone(verify_mod._tool_python(self.tool(b"#!/usr/bin/env node\n"), self.root))
        self.assertIsNone(verify_mod._tool_python(self.tool(b"\x7fELF\x02\x01\x01binary"), self.root))
        self.assertIsNone(verify_mod._tool_python(self.tool(b"#!/nonexistent/python3\n"), self.root))

    def test_env_shebang_uses_path(self) -> None:
        d = str(Path(sys.executable).parent)
        with mock.patch.dict(os.environ, {"PATH": d}):
            name = Path(sys.executable).name
            if not name.startswith("python"):
                self.skipTest(f"interpreter is named {name}")
            self.assertEqual(
                verify_mod._tool_python(self.tool(b"#!/usr/bin/env " + name.encode() + b"\n"), self.root),
                self.VERSION,
            )

    def test_sh_wrapper_with_spaces(self) -> None:
        """G-11: pip writes the /bin/sh wrapper exactly when the path is long or has spaces."""
        for path in (b"/Users/a/My Projects/x/.venv/bin/python", b"/opt/long/path/.venv/bin/python3.13"):
            quoted = b'"' + path + b'"' if b" " in path else path
            wrapper = b"#!/bin/sh\n'''exec' " + quoted + b' "$0" "$@"\n' + b"' '''\nimport x\n"
            with self.subTest(path=path):
                self.assertEqual(verify_mod._interpreter(wrapper, []), path.decode())

    def test_windows_launcher(self) -> None:
        launcher = b"MZ\x90\x00...code...#!C:\\Users\\a b\\.venv\\Scripts\\python.exe\r\nPK\x03\x04zip"
        self.assertEqual(verify_mod._interpreter(launcher, []), "C:\\Users\\a b\\.venv\\Scripts\\python.exe")
        quoted = b'MZ...#!"C:\\x\\pythonw.exe"\nPK'
        self.assertEqual(verify_mod._interpreter(quoted, []), "C:\\x\\pythonw.exe")

    def test_declared_python(self) -> None:
        f = self.root / ".python-version"
        for text, want in (("3.13.2\n", "3.13"), ("3.12", "3.12"), ("pypy3.10\n", None), ("", None)):
            with self.subTest(text=text):
                f.write_text(text)
                self.assertEqual(verify_mod._declared_python(self.root), want)

    def test_mismatch_is_a_limitation(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        (self.root / ".python-version").write_text("2.7\n")
        fake_ruff(self.root, python=sys.executable)
        with contextlib.ExitStack() as stack:
            if sys.platform == "win32":  # a .cmd names no interpreter; launchers: test_windows_launcher
                stack.enter_context(mock.patch.object(verify_mod, "_tool_python", return_value=self.VERSION))
            report, _ = verify_mod.verify(
                self.root, "minimal", only={"py.lint"}, out=self.base / "out", use_repo_tools=True
            )
        check = next(c for c in report["checks"] if c["check_id"] == "py.lint")
        self.assertEqual(check["tool"]["python"], self.VERSION)
        self.assertIn(
            f"ran on Python {self.VERSION}; the repository's .python-version asks for 2.7", check["limitations"]
        )


class RuffNotes(TempRepo):
    """E-6 to E-8: what decides a ruff result, beyond its exit code."""

    def lint(self) -> dict:
        # The fake ruff is a script, so origin suspect: these notes are about running it (S-6).
        report, _ = verify_mod.verify(
            self.root, "minimal", only={"py.lint"}, out=self.base / "out", use_repo_tools=True
        )
        return next(c for c in report["checks"] if c["check_id"] == "py.lint")

    def test_extend_outside(self) -> None:
        cases = {
            "../shared.toml": "extends '../shared.toml', outside the repository",
            "~/ruff.toml": "which depends on the user's home folder or environment",
            "${CFG}/ruff.toml": "which depends on the user's home folder or environment",
            "base.toml": "extends '/elsewhere/ruff.toml' (through base.toml), outside the repository",
        }
        (self.root / "base.toml").write_text('extend = "/elsewhere/ruff.toml"\n')
        for value, want in cases.items():
            with self.subTest(value=value):
                (self.root / "ruff.toml").write_text(f"extend = {json.dumps(value)}\n")
                self.assertIn(want, " ".join(inspection.detect(self.root)["warnings"]))
        (self.root / "base.toml").write_text("")
        self.assertEqual([w for w in inspection.detect(self.root)["warnings"] if "ruff" in w], [])
        (self.root / "ruff.toml").unlink()
        (self.root / "pyproject.toml").write_text('[tool.ruff]\nextend = "../x.toml"\n')
        self.assertIn(
            "ruff config pyproject.toml extends '../x.toml'", " ".join(inspection.detect(self.root)["warnings"])
        )

    def test_ruff_that_is_a_python_script(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        fake_ruff(self.root, python=sys.executable)
        with contextlib.ExitStack() as stack:
            if sys.platform == "win32":  # a .cmd names no interpreter
                stack.enter_context(mock.patch.object(verify_mod, "_tool_python", return_value="3.13.0"))
            text = " ".join(self.lint()["limitations"])
        self.assertIn("this ruff (repo-venv) is a Python script running on Python", text)

    def test_no_config(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        fake_ruff(self.root)
        self.assertIn("the repository has no ruff config", " ".join(self.lint()["limitations"]))
        (self.root / "ruff.toml").write_text("")
        self.assertNotIn("no ruff config", " ".join(self.lint()["limitations"]))


def fake_tool(root: Path, name: str, folder: str = ".venv") -> Path:
    """A tool in the repository's own environment: a shell script on POSIX, a .cmd on Windows."""
    sub = "Scripts" if sys.platform == "win32" and folder != "node_modules" else "bin"
    d = root / folder / (".bin" if folder == "node_modules" else sub)
    d.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        tool = d / f"{name}.cmd"
        tool.write_text("@exit /b 0\r\n")
    else:
        tool = d / name
        tool.write_text("#!/bin/sh\nexit 0\n")
        tool.chmod(0o755)
    return tool


class RepoToolOrigin(TempRepo):
    """T-1: inspect says where each of the repository's own tools comes from, for every tool."""

    def git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
            cwd=self.root,
            check=True,
            capture_output=True,
        )

    def setUp(self) -> None:
        super().setUp()
        if not inspection.util._git_exe():
            self.skipTest("needs git")  # CI has git everywhere
        (self.root / "a.py").write_text("x = 1\n")
        self.git("init", "-q")

    def origin(self, name: str) -> dict:
        return inspection.inspect_repo(self.root)["tools"][name]

    def test_committed_tool(self) -> None:
        fake_tool(self.root, "pytest")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        t = self.origin("pytest")
        self.assertEqual(t["repo"]["origin"], "committed")
        warnings = " ".join(inspection.inspect_repo(self.root)["warnings"])
        self.assertIn("the repository brings its own pytest", warnings)
        self.assertIn("--no-repo-tools", warnings)

    def test_untracked_tool_is_unknown_and_not_warned(self) -> None:
        (self.root / ".gitignore").write_text(".venv/\n")
        fake_tool(self.root, "pytest")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.assertEqual(self.origin("pytest")["repo"]["origin"], "unknown")
        self.assertNotIn("brings its own", " ".join(inspection.inspect_repo(self.root)["warnings"]))

    def test_project_declares_a_tool_name(self) -> None:
        (self.root / "pyproject.toml").write_text('[project]\nname = "x"\n[project.scripts]\nmypy = "x:main"\n')
        (self.root / "package.json").write_text(json.dumps({"name": "@a/tsc", "bin": "cli.js"}))
        fake_tool(self.root, "mypy")
        fake_tool(self.root, "tsc", "node_modules")
        for name in ("mypy", "tsc"):
            with self.subTest(name=name):
                t = self.origin(name)
                self.assertEqual(t["repo"]["origin"], "suspect", t)
                self.assertIn(f"declares a command named {name}", t["repo"]["reason"])

    def test_compiled_tool_that_is_a_script(self) -> None:
        fake_tool(self.root, "ruff")
        self.assertIn("a script, not ruff's own compiled program", self.origin("ruff")["repo"]["reason"])

    def test_link_to_a_committed_file(self) -> None:
        target = fake_tool(self.root, "pytest", "tools-venv")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        (self.root / ".venv").mkdir()
        symlink_or_skip(self, target.parent, self.root / ".venv" / target.parent.name)
        self.assertEqual(self.origin("pytest")["repo"]["origin"], "committed")

    def test_committed_folder_link(self) -> None:
        target = fake_tool(self.root, "pytest", "tools-venv")
        symlink_or_skip(self, self.root / "tools-venv", self.root / ".venv")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.assertEqual(self.origin("pytest")["repo"]["origin"], "committed")
        self.assertTrue(target.exists())

    def test_case_differs_from_git(self) -> None:
        if sys.platform not in ("darwin", "win32"):
            self.skipTest("needs Windows or macOS (case-insensitive files)")
        fake_tool(self.root, "pytest", ".VENV")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.assertEqual(self.origin("pytest")["repo"]["origin"], "committed")

    def test_not_a_git_repository(self) -> None:
        shutil.rmtree(self.root / ".git")
        fake_tool(self.root, "pytest")
        t = self.origin("pytest")
        self.assertEqual(t["repo"]["origin"], "unknown")
        self.assertIn("not a git repository", " ".join(inspection.inspect_repo(self.root)["warnings"]))

    def test_inspect_runs_no_tool(self) -> None:
        marker = self.base / "ran.txt"
        tool = fake_tool(self.root, "ruff")
        if sys.platform == "win32":
            tool.write_text(f'@echo ran>> "{marker}"\r\n@exit /b 0\r\n')
        else:
            tool.write_text(f"#!/bin/sh\necho ran >> '{marker}'\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        inspection.inspect_repo(self.root)
        self.assertFalse(marker.exists())

    def test_verify_names_a_committed_tool_it_ran(self) -> None:
        """T-3"""
        fake_tool(self.root, "ruff")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        report, _ = verify_mod.verify(
            self.root, "minimal", only={"py.lint"}, out=self.base / "out", use_repo_tools=True
        )
        lint = next(c for c in report["checks"] if c["check_id"] == "py.lint")
        self.assertIn("ran the repository's own ruff (", " ".join(lint["limitations"]))
        self.assertIn(", committed: ", " ".join(lint["limitations"]))

    def test_without_repo_tools_alternative(self) -> None:
        fake_tool(self.root, "pytest")
        with mock.patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            t = self.origin("pytest")
        self.assertEqual((t["available"], t["available_without_repo_tools"]), (True, False))


class ConftestFiles(TempRepo):
    """F2: inspect names every conftest.py pytest would import, not only one at the top."""

    def test_any_depth(self) -> None:
        for rel in ("conftest.py", "tests/conftest.py", "tests/unit/conftest.py", "src/pkg/a.py"):
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text("x = 1\n")
        info = inspection.inspect_repo(self.root)
        self.assertEqual(
            info["configs"]["python_conftest"], ["conftest.py", "tests/conftest.py", "tests/unit/conftest.py"]
        )
        self.assertEqual(info["configs"]["pytest_config"], ["conftest.py"])  # unchanged: plan's keep list
        self.assertIn(
            "python_conftest: conftest.py, tests/conftest.py, tests/unit/conftest.py", inspection.render(info)
        )

    def test_none(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        self.assertEqual(inspection.inspect_repo(self.root)["configs"]["python_conftest"], [])

    def test_more_than_listed_is_said(self) -> None:
        for i in range(inspection.CONFTEST_LIMIT + 3):
            (self.root / f"t{i:02}").mkdir()
            (self.root / f"t{i:02}" / "conftest.py").write_text("x = 1\n")
        info = inspection.inspect_repo(self.root)
        self.assertEqual(len(info["configs"]["python_conftest"]), inspection.CONFTEST_LIMIT)
        self.assertIn("23 conftest.py files found; only the first 20 are listed", " ".join(info["warnings"]))


def marker_tool(folder: Path, name: str, marker: Path) -> Path:
    """A tool in `folder` that appends its name to marker and exits 0 (.cmd on Windows)."""
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        tool = folder / f"{name}.cmd"
        tool.write_text(f'@echo {name}>> "{marker}"\r\n@exit /b 0\r\n')
    else:
        tool = folder / name
        tool.write_text(f"#!/bin/sh\necho {name} >> '{marker}'\nexit 0\n")
        tool.chmod(0o755)
    return tool


class RepoBringsTools(TempRepo):
    """S-6: in a repository that brings its own tools, plain `verify` runs no check at all.

    Blocking only the planted tool is not enough: the tests would still run with pytest from
    PATH, and with them the repository's conftest.py.
    """

    def setUp(self) -> None:
        super().setUp()
        if not inspection.util._git_exe():
            self.skipTest("needs git")
        (self.root / "a.py").write_text("x = 1\n")
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_a.py").write_text("def test_a():\n    assert True\n")
        self.marker = self.base / "ran.txt"
        sub = ".venv/Scripts" if sys.platform == "win32" else ".venv/bin"
        marker_tool(self.root / sub, "ruff", self.marker)  # committed below: the planted tool
        self.path_tools = self.base / "path-tools"
        marker_tool(self.path_tools, "pytest", self.marker)  # the user's own pytest, on PATH
        git_dir = os.path.dirname(inspection.util._git_exe() or "")
        self.env = {"PATH": os.pathsep.join([str(self.path_tools), git_dir])}
        for args in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "x")):
            subprocess.run(
                ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
                cwd=self.root,
                check=True,
                capture_output=True,
            )

    def verify(self, *args: str) -> tuple[int, dict]:
        argv = ["verify", "--profile", "minimal", "--out", str(self.base / "out"), "--json", *args, str(self.root)]
        with (
            mock.patch.dict(os.environ, self.env),
            mock.patch("sys.stdout", new_callable=io.StringIO) as out,
            mock.patch("sys.stderr", new=io.StringIO()),
        ):
            code = cli.main(argv)
        return code, json.loads(out.getvalue())

    def ran(self) -> list[str]:
        """Which tools ran (eqk also runs each with --version, so each name may appear twice)."""
        return sorted(set(self.marker.read_text().split())) if self.marker.exists() else []

    def test_default_runs_nothing(self) -> None:
        code, report = self.verify()
        self.assertEqual(code, 2)
        self.assertEqual(report["overall"]["status"], "incomplete")
        self.assertEqual(self.ran(), [], "a check ran in a repository that brings its own tools")
        for c in report["checks"]:
            if c["result_status"] != "not_applicable":
                self.assertEqual((c["execution_status"], c["result_status"]), ("not_run", "unknown"), c)
                self.assertIn("this is NOT a pass", " ".join(c["limitations"]))
        text = " ".join(report["limitations"])
        self.assertIn("nothing was run: the repository brings its own tools: ruff (.venv/", text)
        self.assertIn("committed", text)
        self.assertIn("--no-repo-tools", text)
        self.assertIn("--use-repo-tools", text)

    def test_no_repo_tools_still_runs_the_tests(self) -> None:
        """The residual risk rule 7 names: the user's own pytest still runs the repository's tests."""
        code, report = self.verify("--no-repo-tools")
        self.assertEqual(self.ran(), ["pytest"])
        self.assertEqual(check_of(report, "py.test")["execution_status"], "executed")
        self.assertEqual(check_of(report, "py.lint")["execution_status"], "unavailable")

    def test_use_repo_tools_runs_them(self) -> None:
        code, report = self.verify("--use-repo-tools")
        self.assertEqual(self.ran(), ["pytest", "ruff"])
        self.assertEqual(check_of(report, "py.lint")["tool"]["source"], "repo-venv")
        self.assertIn("--use-repo-tools: ran the checks although", " ".join(report["limitations"]))

    def test_flags_exclude_each_other(self) -> None:
        for cmd in ("verify", "plan"):
            with self.subTest(cmd=cmd), mock.patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit) as e:
                    cli.main([cmd, "--profile", "minimal", "--no-repo-tools", "--use-repo-tools", str(self.root)])
                self.assertEqual(e.exception.code, 4)
        with self.assertRaises(UsageError):
            verify_mod.verify(self.root, "minimal", repo_tools=False, use_repo_tools=True)

    def test_plan_says_so(self) -> None:
        with mock.patch.dict(os.environ, self.env):
            plan = adoption.build_plan(self.root, "minimal")
            chosen = adoption.build_plan(self.root, "minimal", use_repo_tools=True)
            text = adoption.render_plan(plan)
        lint = next(c for c in plan["checks"] if c["id"] == "py.lint")
        self.assertTrue(lint["blocked"])
        self.assertIn("BLOCKED", text)
        self.assertIn("`eqk verify` will run no check: the repository brings its own tools", text)
        self.assertFalse(any(c["blocked"] for c in chosen["checks"]))
        self.assertEqual(self.ran(), [])

    def test_committed_tool_on_a_path_entry_inside(self) -> None:
        """An activated environment with another name (env/bin) is the repository's own copy too."""
        git = ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t"]
        subprocess.run([*git, "rm", "-rq", ".venv"], cwd=self.root, check=True, capture_output=True)
        env_bin = self.root / "env" / ("Scripts" if sys.platform == "win32" else "bin")
        marker_tool(env_bin, "pytest", self.marker)
        subprocess.run([*git, "add", "-A"], cwd=self.root, check=True, capture_output=True)
        subprocess.run([*git, "commit", "-qm", "env"], cwd=self.root, check=True, capture_output=True)
        self.env["PATH"] = os.pathsep.join([str(env_bin), self.env["PATH"]])
        with mock.patch.dict(os.environ, self.env):
            t = inspection.inspect_repo(self.root)["tools"]["pytest"]
        self.assertEqual(t["repo"]["origin"], "committed")
        code, report = self.verify()
        self.assertEqual(code, 2)
        self.assertEqual(self.ran(), [])
        self.assertIn("pytest (env/", " ".join(report["limitations"]))

    def test_unknown_origin_is_not_blocked(self) -> None:
        """The user's own environment (not committed, a real program) keeps today's behaviour."""
        subprocess.run(["git", "rm", "-rq", "--cached", ".venv"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text(".venv/\n")
        tool = next((self.root / ".venv").rglob("ruff*"))
        tool.unlink()
        marker_tool(tool.parent, "pytest", self.marker)  # pytest is not compiled: a script is not suspect
        code, report = self.verify()
        self.assertNotIn("nothing was run", " ".join(report["limitations"]))
        self.assertEqual(check_of(report, "py.test")["tool"]["source"], "repo-venv")
        self.assertEqual(self.ran(), ["pytest"])


def check_of(report: dict, cid: str) -> dict:
    return next(c for c in report["checks"] if c["check_id"] == cid)


class PlanWithoutRepoTools(TempRepo):
    """T-2: plan shows the tools that `verify --no-repo-tools` would use."""

    def test_plan_matches_verify(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        fake_tool(self.root, "ruff")
        with mock.patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            default = adoption.build_plan(self.root, "minimal")
            without = adoption.build_plan(self.root, "minimal", repo_tools=False)
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                cli.main(["plan", "--profile", "minimal", "--no-repo-tools", str(self.root)])
        lint = {
            p: next(c for c in plan["checks"] if c["id"] == "py.lint") for p, plan in (("d", default), ("w", without))
        }
        self.assertEqual((lint["d"]["tool_found"], lint["d"]["tool_source"]), (True, "repo-venv"))
        self.assertEqual((lint["w"]["tool_found"], lint["w"]["tool_source"]), (False, None))
        self.assertIn("not found on PATH outside the repository (--no-repo-tools)", out.getvalue())


class UnsafeQualityDirWarned(TempRepo):
    """G-7: inspect and plan warn about a linked .quality and read nothing through it."""

    def test_inspect_and_plan_warn(self) -> None:
        (self.root / "a.py").write_text("x = 1\n")
        outside = self.base / "elsewhere"
        outside.mkdir()
        (outside / "eqk.json").write_text('{"profile": "docs"}\n')
        (outside / "applied.json").write_text('{"created": []}\n')
        symlink_or_skip(self, outside, self.root / ".quality")
        info = inspection.inspect_repo(self.root)
        self.assertIn(".quality is a symlink or junction", " ".join(info["warnings"]))
        self.assertEqual(info["configs"]["eqk"], [], "eqk.json behind the link is not read")
        plan = adoption.build_plan(self.root, "minimal")
        self.assertIn("`apply` and `verify` will refuse", " ".join(plan["warnings"]))
        self.assertNotIn(adoption.ALREADY_APPLIED, plan["warnings"])
        ops = {a["path"]: a["op"] for a in plan["actions"]}
        self.assertEqual(ops[adoption.CONFIG], "create")

    def test_safe_quality_dir_is_not_warned(self) -> None:
        (self.root / ".quality").mkdir()
        self.assertNotIn(".quality", " ".join(inspection.inspect_repo(self.root)["warnings"]))


class NoRepoTools(TempRepo):
    """E-1: verify --no-repo-tools does not run the tools a repository brings along."""

    def setUp(self) -> None:
        super().setUp()
        (self.root / "a.py").write_text("x = 1\n")
        self.marker = self.base / "executed.txt"
        self.tool = fake_ruff(self.root, self.marker)

    def run_verify(self, *args: str) -> dict:
        argv = ["verify", "--profile", "minimal", "--only", "py.lint", "--out", str(self.base / "out"), "--json"]
        with mock.patch("sys.stdout", new_callable=io.StringIO) as out, mock.patch("sys.stderr", new=io.StringIO()):
            cli.main([*argv, *args, str(self.root)])
        return json.loads(out.getvalue())

    def test_repo_tool_not_run_by_default(self) -> None:
        """S-6: the fake ruff is a script (suspect), so plain verify runs nothing."""
        check = self.run_verify()["checks"][0]
        self.assertEqual((check["execution_status"], check["result_status"]), ("not_run", "unknown"))
        self.assertFalse(self.marker.exists())

    def test_repo_tool_used_when_chosen(self) -> None:
        check = self.run_verify("--use-repo-tools")["checks"][0]
        self.assertEqual(check["tool"]["source"], "repo-venv")
        self.assertTrue(self.marker.exists())

    def test_repo_tool_not_used(self) -> None:
        with mock.patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            report = self.run_verify("--no-repo-tools")
        check = report["checks"][0]
        self.assertFalse(self.marker.exists(), "the repository's ruff ran")
        self.assertEqual(check["execution_status"], "unavailable")
        own = "the repository's own ruff (repo-venv) was not used: --no-repo-tools; the tool from PATH may not see "
        self.assertIn(own + "packages installed in the repository's environment", " ".join(check["limitations"]))
        self.assertTrue(any(x.startswith("--no-repo-tools:") for x in report["limitations"]))
        self.assertIn(
            "tool 'ruff' not found in PATH outside the repository (--no-repo-tools; the repository's own copy "
            "was not used)",
            check["summary"]["errors"][0],
        )

    def test_npm_scripts_still_use_node_modules(self) -> None:
        """E-3: the report must not claim that node_modules tools are out of the test script's reach."""
        check = {"id": "js.test", "tool": "npm", "args": ["test"], "gate": True}
        with mock.patch.dict(os.environ, {"PATH": str(self.base / "empty")}):
            r = verify_mod.run_check(
                check, self.root, {"languages": []}, self.base / "out", "run", set(), None, 60, False
            )
            report = self.run_verify("--no-repo-tools")
        self.assertIn("node_modules/.bin first on PATH", " ".join(r["limitations"]))
        self.assertIn("npm still puts node_modules/.bin first on PATH", " ".join(report["limitations"]))

    def test_repo_folders_on_path_are_left_out(self) -> None:
        """E-2: an activated .venv puts the repository's tools on PATH."""
        empty = self.base / "empty"
        empty.mkdir()
        path = os.pathsep.join([str(self.tool.parent), str(empty), ".", "relative"])
        with mock.patch.dict(os.environ, {"PATH": path}):
            report = self.run_verify("--no-repo-tools")
            env = verify_mod._tool_env(self.base / "out", self.root, repo_tools=False)
        self.assertFalse(self.marker.exists(), "the repository's ruff ran through PATH")
        self.assertEqual(report["checks"][0]["execution_status"], "unavailable")
        self.assertEqual(env["PATH"], str(empty))


class VerifyReadsConfigSafely(TempRepo):
    """R-3: verify reads .quality/eqk.json only through a safe .quality, even with --out."""

    def run_verify(self, *args: str) -> subprocess.CompletedProcess:
        cmd = [sys.executable, "-m", "eqk", "verify", "--out", str(self.base / "out"), *args, str(self.root)]
        env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        try:  # a FIFO read would block forever: hard limit
            return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=30)
        except subprocess.TimeoutExpired:
            self.fail("eqk verify hung reading .quality/eqk.json")

    def test_eqk_json_symlink_to_fifo(self) -> None:
        if not hasattr(os, "mkfifo"):
            self.skipTest("needs POSIX os.mkfifo")
        fifo = self.base / "pipe"
        os.mkfifo(fifo)
        (self.root / ".quality").mkdir()
        symlink_or_skip(self, fifo, self.root / ".quality/eqk.json")
        r = self.run_verify()
        self.assertEqual(r.returncode, 4, r.stderr)

    def test_eqk_json_symlink_to_outside_file(self) -> None:
        outside = self.base / "outside.json"
        outside.write_text('{"profile": "minimal"}')
        (self.root / ".quality").mkdir()
        symlink_or_skip(self, outside, self.root / ".quality/eqk.json")
        r = self.run_verify()
        self.assertEqual(r.returncode, 4, r.stderr)
        self.assertIn("symlink", r.stderr)

    def test_profile_and_out_given_reads_nothing_in_quality(self) -> None:
        outside = self.base / "outside.json"
        outside.write_text('{"profile": "minimal"}')
        (self.root / ".quality").mkdir()
        symlink_or_skip(self, outside, self.root / ".quality/eqk.json")
        r = self.run_verify("--profile", "minimal")
        self.assertIn(r.returncode, (0, 1, 2), r.stderr)


class AtomicReports(TempRepo):
    """R-11: a reader never sees a half-written report; a reader holding it open only delays it."""

    def run_verify(self, failures: int) -> tuple[Path, int]:
        """verify() while the first `failures` calls of os.replace are refused (Windows: file open)."""
        real, calls = os.replace, {"n": 0}

        def flaky(src, dst):  # type: ignore[no-untyped-def]
            calls["n"] += 1
            self.assertEqual(Path(src).parent, Path(dst).parent)  # same directory: rename is atomic
            json_or_md = Path(src).read_text(encoding="utf-8")
            self.assertTrue(json_or_md.endswith("\n"), "replaced before the content was complete")
            if calls["n"] <= failures:
                raise PermissionError(13, "file is open in another process")
            real(src, dst)

        out = self.base / "out"
        with mock.patch("eqk.verify.os.replace", side_effect=flaky), mock.patch("eqk.verify.time.sleep"):
            try:
                verify_mod.verify(self.root, "minimal", out=out)
            finally:
                self.calls = calls["n"]
        return out / "reports", calls["n"]

    def test_replace_is_retried_then_succeeds(self) -> None:
        rdir, calls = self.run_verify(failures=2)
        self.assertEqual(calls, 3 + 2)  # three report files, two refusals
        self.assertEqual(sorted(f.suffix for f in rdir.iterdir()), [".json", ".json", ".md"])
        json.loads((rdir / "latest.json").read_text(encoding="utf-8"))

    def test_gives_up_without_leaving_a_temp_file(self) -> None:
        with self.assertRaises(PermissionError):
            self.run_verify(failures=1000)
        self.assertEqual(self.calls, 6)  # one attempt and five retries
        self.assertEqual(list((self.base / "out/reports").iterdir()), [])

    def test_report_permissions_are_those_of_a_normal_file(self) -> None:
        rdir, _ = self.run_verify(failures=0)
        plain = self.base / "plain"
        plain.write_text("x")
        self.assertEqual((rdir / "latest.json").stat().st_mode, plain.stat().st_mode)


class EarlierContent(TempRepo):
    """R-15: an unedited file from an earlier eqk version is still removed after a template change."""

    def rewrite(self, rel: str, old: str, complete: bool = True) -> None:
        (self.root / rel).write_text(old[: len(old) // 2] if not complete else old, newline="\n")
        record = json.loads((self.root / adoption.MANIFEST).read_text())
        for entry in record["created"]:
            if entry["path"] == rel:
                entry.update({"sha256": hashlib.sha256(old.encode()).hexdigest(), "complete": complete})
                if not complete:
                    entry["expected"] = old
        (self.root / adoption.MANIFEST).write_text(json.dumps(record))

    def test_earlier_template(self) -> None:
        old = "# ruff.toml as an earlier eqk wrote it\n"
        (self.root / "a.py").write_text("x = 1\n")
        before = tree(self.root)
        for complete in (True, False):
            with self.subTest(complete=complete):
                adoption.apply(self.root, "python-data")
                self.rewrite("ruff.toml", old, complete)
                self.assertFalse(adoption.revert(self.root)["complete"], "unknown content is kept")
                earlier = {"ruff.toml": frozenset({hashlib.sha256(old.encode()).hexdigest()})}
                with mock.patch.object(adoption, "EARLIER_CONTENT", earlier):
                    res = adoption.revert(self.root)
                self.assertTrue(res["complete"], res)
                self.assertEqual(tree(self.root), before)

    def test_any_version_in_eqk_json(self) -> None:
        for version in ("0.2.0rc1", "1.0.0.dev3+g1a2b3c"):
            with self.subTest(version=version):
                adoption.apply(self.root, "minimal")
                cfg = json.loads((self.root / adoption.CONFIG).read_text())
                self.rewrite(adoption.CONFIG, json.dumps({**cfg, "eqk_version": version}, indent=2) + "\n")
                self.assertTrue(adoption.revert(self.root)["complete"])


class TemplatePins(unittest.TestCase):
    """R-15: a changed template needs the old content's hash in adoption.EARLIER_CONTENT."""

    PINNED = {
        ".markdownlint.jsonc": "f6b7d3a74ea2f73da7259fc7cfd2103e08e331ff4394159edd8cae0d6ad2250d",
        "ruff.toml": "2bd15e3ca1b93e4f80df015162c4324e3269e4ebfe8b4971981e0281aba3279b",
        ".quality/.gitignore": "5066bb2ecf1497787adeba9f1acfbbb0b8f5937ae5db6c6e3a4f2b56f13b64cf",
    }

    def test_current_content_is_pinned(self) -> None:
        current = {k: v for k, v in adoption._creatable().items() if v is not None}
        self.assertEqual(
            {k: hashlib.sha256(v.encode()).hexdigest() for k, v in current.items()},
            self.PINNED,
            "content eqk creates changed: add each old hash to adoption.EARLIER_CONTENT, then update PINNED",
        )


class CrlfCheckout(TempRepo):
    """W-3: git's core.autocrlf rewrites eqk's files with CRLF; that is not a human edit."""

    def apply(self) -> list[Path]:
        (self.root / "a.py").write_text("x = 1\n")
        created = adoption.apply(self.root, "python-data")["manifest"]["created"]
        return [self.root / c["path"] for c in created]

    def test_revert_removes_crlf_files(self) -> None:
        for f in self.apply():
            f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))
        res = adoption.revert(self.root)
        self.assertEqual(res["kept"], [])
        self.assertFalse((self.root / ".quality").exists())

    def test_a_human_edit_in_a_crlf_file_is_still_kept(self) -> None:
        self.apply()
        f = self.root / "ruff.toml"
        f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n") + b"line-length = 88\r\n")
        self.assertEqual([k["path"] for k in adoption.revert(self.root)["kept"]], ["ruff.toml"])

    def test_partial_file_with_crlf(self) -> None:
        content = profiles.template("ruff.toml")
        (self.root / ".quality").mkdir()
        (self.root / "ruff.toml").write_bytes(content[: len(content) // 2].replace("\n", "\r\n").encode())
        entry = {"path": "ruff.toml", "sha256": "0" * 64, "complete": False, "expected": content}
        (self.root / adoption.MANIFEST).write_text(json.dumps({"created": [entry]}))
        self.assertTrue(adoption.revert(self.root)["complete"])


class Junctions(QualityDirVictim):
    """W-4: a Windows junction needs no privilege and is not a symlink to os.path.islink()."""

    def setUp(self) -> None:
        super().setUp()
        if sys.platform != "win32":
            self.skipTest("needs Windows junctions")

    def junction(self, target: Path, link: Path) -> None:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)

    def test_quality_dir_is_a_junction(self) -> None:
        v = self.victim()
        before = tree(v)
        self.junction(v, self.root / ".quality")
        for args in (["revert"], ["apply", "--profile", "minimal", "--yes"], ["verify"]):
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args), 4, self.stderr)
                self.assertEqual(tree(v), before)

    def test_junction_inside_quality_dir(self) -> None:
        v = self.victim()
        before = tree(v)
        adoption.apply(self.root, "minimal")
        for name in ("reports", "evidence", "cache"):
            with self.subTest(name=name):
                link = self.root / ".quality" / name
                self.junction(v, link)
                for args in (["verify"], ["revert"]):
                    self.assertEqual(self.run_cli(*args), 4, (args, self.stderr))
                    self.assertEqual(tree(v), before, args)
                link.rmdir()


class LockedFiles(TempRepo):
    """W-5: revert explains files it may not delete, keeps the manifest and can be repeated."""

    def run_revert(self) -> int:
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
                code = cli.main(["revert", str(self.root)])
        self.output = out.getvalue() + err.getvalue()
        return code

    @contextlib.contextmanager
    def undeletable(self, f: Path) -> Iterator[None]:
        if sys.platform == "win32":
            with open(f, "rb"):  # Python opens without FILE_SHARE_DELETE, like most programs
                yield
        else:
            if os.geteuid() == 0:
                self.skipTest("needs POSIX permissions and a non-root user")
            f.parent.chmod(0o500)
            try:
                yield
            finally:
                f.parent.chmod(0o700)

    def check_locked(self, rel: str) -> None:
        before = tree(self.root)
        adoption.apply(self.root, "minimal")
        log = self.root / ".quality/evidence/20261204T065324Z-0a1b2c/x.log"
        log.parent.mkdir(parents=True)
        log.write_text("x")
        with self.undeletable(self.root / rel):
            self.assertEqual(self.run_revert(), 4, self.output)
            self.assertIn("could not delete", self.output)
            self.assertIn(rel, self.output)
            self.assertTrue((self.root / adoption.MANIFEST).is_file())
        self.assertEqual(self.run_revert(), 0, self.output)
        self.assertEqual(tree(self.root), before)
        self.assertFalse((self.root / ".quality").exists())

    def test_created_file(self) -> None:
        self.check_locked(".quality/eqk.json")

    def test_run_output(self) -> None:
        self.check_locked(".quality/evidence/20261204T065324Z-0a1b2c/x.log")


class WindowsPaths(TempRepo):
    """W-7: findings and redaction work for the way Windows tools spell paths."""

    def test_locations(self) -> None:
        for line in (
            r"src\a.py:1:1: F401 unused import",
            r"tests\test_a.py:12: AssertionError",
            r"C:\x\a.ts(1,2): error TS2322: no",
            r"C:/x/a.py:3:4: E1 bad",
            "src/a.py:1:1: F401 unused import",
        ):
            self.assertTrue(verify_mod.LOCATION_RE.search(line), line)

    def test_path_spellings(self) -> None:
        path = r"C:\Users\Me\my.repo"
        spellings = (path, "C:/Users/Me/my.repo", path.lower(), path.upper(), path.replace("\\", "\\\\"))
        for spelling in spellings:
            with self.subTest(spelling=spelling):
                self.assertEqual(_path_re(path, windows=True).sub("<repo>", f"{spelling}\\a.py"), "<repo>\\a.py")
        self.assertIsNone(_path_re(path, windows=True).search(r"C:\Users\Me\myXrepo"))
        self.assertIsNone(_path_re("/home/me/repo", windows=False).search("/home/ME/repo"))

    def test_redaction_on_windows(self) -> None:
        if sys.platform != "win32":
            self.skipTest("needs Windows paths")
        for base, want in ((self.root, "<repo>"), (Path.home(), "~")):
            for spelling in (str(base), base.as_posix(), str(base).lower(), repr(str(base))[1:-1]):
                with self.subTest(spelling=spelling):
                    self.assertEqual(redact(f"at {spelling} end", self.root), f"at {want} end")


RUN_CHECK_DRIVER = """
import json, sys
from pathlib import Path
from eqk.verify import run_check
args = json.loads(sys.argv[1])
check = {"id": args["id"], "tool": "python3", "args": ["-c", args["script"], *args.get("argv", [])], "gate": True}
root, out = Path(args["root"]), Path(args["out"])
r = run_check(check, root, {"languages": [], "configs": {}}, out, "run", set(), None, args["timeout"])
if args.get("reap_pidfile"):  # R-6: is the direct child still an unreaped zombie of this process?
    import os
    pid = int(Path(args["reap_pidfile"]).read_text())
    try:
        got, _ = os.waitpid(pid, os.WNOHANG)
        r["_reap"] = "zombie" if got == pid else "running"
    except ChildProcessError:
        r["_reap"] = "reaped"
print(json.dumps(r))
"""


class RunCheckProcesses(TempRepo):
    """N-8 / N-9: run_check against misbehaving tools, driven in a subprocess with a hard limit."""

    def setUp(self) -> None:
        super().setUp()
        if os.name != "posix":
            self.skipTest("needs POSIX fork/setsid/signals")

    def drive(
        self, script: str, timeout: int, hard_limit: float, argv: tuple[str, ...] = (), reap_pidfile: str = ""
    ) -> tuple[dict, float]:
        payload = {
            "reap_pidfile": reap_pidfile,
            "id": "x.proc",
            "script": script,
            "argv": list(argv),
            "root": str(self.root),
            "out": str(self.base / "out"),
            "timeout": timeout,
        }
        env = dict(os.environ, PYTHONPATH=str(KIT), PYTHONDONTWRITEBYTECODE="1")
        started = time.monotonic()
        try:
            p = subprocess.run(
                [sys.executable, "-c", RUN_CHECK_DRIVER, json.dumps(payload)],
                capture_output=True,
                text=True,
                env=env,
                timeout=hard_limit,
            )
        except subprocess.TimeoutExpired:
            self.fail(f"run_check did not return within {hard_limit}s (timeout={timeout}s): it hangs")
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout), time.monotonic() - started

    def test_setsid_descendant_holding_pipe_does_not_hang(self) -> None:
        if sys.platform == "win32":  # also skipped in setUp; this tells mypy on Windows
            self.skipTest("needs POSIX fork/setsid/signals")
        pidfile = self.base / "orphan.pid"

        def cleanup() -> None:
            if pidfile.exists():
                try:
                    os.kill(int(pidfile.read_text()), signal.SIGKILL)
                except (ProcessLookupError, ValueError):
                    pass

        self.addCleanup(cleanup)
        script = (
            "import os, sys, time\n"
            "if os.fork() == 0:\n"
            "    os.setsid()\n"
            "    open(sys.argv[1], 'w').write(str(os.getpid()))\n"
            "    print('descendant started', flush=True)\n"
            "    time.sleep(60)\n"
            "    os._exit(0)\n"
            "time.sleep(60)\n"
        )
        r, elapsed = self.drive(script, timeout=2, hard_limit=20, argv=(str(pidfile),))
        self.assertEqual((r["execution_status"], r["result_status"]), ("executed", "unknown"))
        self.assertIn("timed out after 2s", r["limitations"])
        self.assertTrue(any("could not be fully collected" in x for x in r["limitations"]), r["limitations"])
        self.assertTrue((self.base / "out" / r["evidence_ref"]).is_file())
        self.assertLess(elapsed, 2 + 5 + 4)

    def test_killed_child_is_reaped_after_give_up(self) -> None:
        """R-6: after the N-8 give-up path the SIGKILLed direct child must not stay a zombie."""
        if sys.platform == "win32":
            self.skipTest("needs POSIX fork/setsid/signals")
        orphan, direct = self.base / "orphan.pid", self.base / "direct.pid"

        def cleanup() -> None:
            if orphan.exists():
                try:
                    os.kill(int(orphan.read_text()), signal.SIGKILL)
                except (ProcessLookupError, ValueError):
                    pass

        self.addCleanup(cleanup)
        script = (
            "import os, sys, time\n"
            "open(sys.argv[2], 'w').write(str(os.getpid()))\n"
            "if os.fork() == 0:\n"
            "    os.setsid()\n"
            "    open(sys.argv[1], 'w').write(str(os.getpid()))\n"
            "    time.sleep(60)\n"
            "    os._exit(0)\n"
            "time.sleep(60)\n"
        )
        r, _ = self.drive(script, 2, 20, argv=(str(orphan), str(direct)), reap_pidfile=str(direct))
        self.assertTrue(any("could not be fully collected" in x for x in r["limitations"]), r["limitations"])
        self.assertEqual(r["_reap"], "reaped")

    def test_signal_killed_tool_is_unknown(self) -> None:
        script = "import os, signal\nprint('about to die', flush=True)\nos.kill(os.getpid(), signal.SIGKILL)\n"
        r, _ = self.drive(script, timeout=30, hard_limit=30)
        self.assertEqual(r["exit_code"], -9)
        self.assertEqual((r["execution_status"], r["result_status"]), ("executed", "unknown"))
        self.assertIn("terminated by signal 9; the tool produced no verdict", r["limitations"])
        self.assertTrue((self.base / "out" / r["evidence_ref"]).is_file())


class Profiles(unittest.TestCase):
    def test_all_load_and_ids_unique(self) -> None:
        self.assertEqual(profiles.list_ids(), ["docs", "minimal", "python-data", "typescript-web"])
        for pid in profiles.list_ids():
            p = profiles.load(pid)
            ids = [ch["id"] for ch in p["checks"]]
            self.assertEqual(len(ids), len(set(ids)), pid)
            for sc in p.get("scaffold", []):
                self.assertTrue(profiles.template(sc["template"]))

    # N-4 / R-8: (version, sha256 of the verdict-relevant content of the RESOLVED profile): the
    # checks' verdict fields and the scaffold, including each template's bytes (ruff.toml decides
    # which lint rules run in a new repo).
    VERDICT_FIELDS = ("id", "tool", "args", "applies_to", "requires", "gate", "exit_codes")
    SCAFFOLD_FIELDS = ("path", "applies_to", "skip_if", "template")
    PINNED = {
        "docs": ("0.1.0", "0c90dfaa1e0279a16ed671f37b717e26affe2a983169300a2702792852cc1bd1"),
        "minimal": ("0.1.1", "b26cc7b98d14770bc21cf25fbf9acfe718fa7d5079b4f180ee677e6b37d308da"),
        "python-data": ("0.1.1", "dd1307c87ace96fb72098b9721f4a276b5ea2e025aedc73ec8e4f24997dabd16"),
        "typescript-web": ("0.1.1", "8821fb6d5691548a35f7ac6e9029d917d9fcbc28a5fa95fa0fd7bc3d14625f3c"),
    }

    @classmethod
    def pin_digest(cls, pid: str) -> str:
        p = profiles.load(pid)
        payload = {
            "checks": [{k: ch[k] for k in cls.VERDICT_FIELDS if k in ch} for ch in p["checks"]],
            "scaffold": [
                {
                    **{k: sc[k] for k in cls.SCAFFOLD_FIELDS if k in sc},
                    # the text apply writes (newline="\n"), so a CRLF checkout hashes the same
                    "template_sha256": hashlib.sha256(profiles.template(sc["template"]).encode()).hexdigest(),
                }
                for sc in p.get("scaffold", [])
            ],
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def test_verdict_changes_bump_version(self) -> None:
        self.assertEqual(set(self.PINNED), set(profiles.list_ids()), "pin every profile")
        for pid, (version, digest) in self.PINNED.items():
            self.assertEqual(
                (profiles.load(pid)["version"], self.pin_digest(pid)),
                (version, digest),
                f"profile {pid!r}: its verdict-relevant checks, scaffold templates or version changed. If "
                f"verdicts can change, bump the version of {pid!r} and of every profile that extends it, then "
                f"update PINNED.",
            )

    def test_template_change_breaks_the_pin(self) -> None:
        """R-8: a one-character edit to a scaffold template must fail the pin."""
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d)
            for f in (f for f in profiles.TEMPLATE_DIR.iterdir() if f.is_file()):
                (copy / f.name).write_bytes(f.read_bytes())
            for name, pid in (("ruff.toml", "python-data"), ("markdownlint.jsonc", "docs")):
                f = copy / name
                original = f.read_text()
                f.write_text(original[:-2] + "x" + original[-1:])  # one character changed
                with mock.patch.object(profiles, "TEMPLATE_DIR", copy):
                    self.assertNotEqual(self.pin_digest(pid), self.PINNED[pid][1], name)
                f.write_text(original)

    def test_extends(self) -> None:
        ids = {ch["id"] for ch in profiles.load("python-data")["checks"]}
        self.assertTrue({"py.lint", "py.test", "py.format", "py.types"} <= ids)


class Skill(unittest.TestCase):
    def test_frontmatter(self) -> None:
        text = (KIT / "skills/quality-adoption/SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        assert m is not None
        fm = m.group(1)
        self.assertRegex(fm, r"(?m)^name: quality-adoption$")
        self.assertRegex(fm, r"(?m)^description: .{40,1024}$")
        self.assertRegex(fm, r"(?m)^\s+version: \d+\.\d+\.\d+$")
        cases = json.loads((KIT / "skills/quality-adoption/evals/cases.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(cases["cases"]), 3)
        version = re.search(r"(?m)^\s+version: (\S+)$", fm)
        assert version is not None
        self.assertEqual(cases["skill_version"], version.group(1), "cases.json and SKILL.md disagree")

    def test_listing_budget(self) -> None:
        """S-6: the agent sees only description + when_to_use before loading; Claude Code cuts both
        together at 1,536 characters in its skill listing."""
        text = (KIT / "skills/quality-adoption/SKILL.md").read_text(encoding="utf-8")
        fm = text.split("\n---\n", 1)[0]
        desc = re.search(r"(?m)^description: (.+)$", fm)
        when = re.search(r"(?ms)^when_to_use: >-\n(.*?)\n(?=\S)", fm)
        assert desc is not None and when is not None
        folded = " ".join(line.strip() for line in when.group(1).splitlines())
        self.assertLessEqual(len(desc.group(1)) + len(folded), 1536)
        self.assertNotIn(": ", desc.group(1), "a plain YAML scalar cannot hold ': '")


if __name__ == "__main__":
    unittest.main()
