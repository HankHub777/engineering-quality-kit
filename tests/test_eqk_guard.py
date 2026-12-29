"""Tests for the eqk-guard plugin (plugins/eqk-guard).

Stdlib only; needs git and /bin/sh. Works with Python 3.9+ (macOS /usr/bin/python3 is 3.9).
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stdout
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN = os.path.join(ROOT, "plugins", "eqk-guard")
HERE = os.path.join(PLUGIN, "hooks")
sys.path[:0] = [HERE, PLUGIN]
import eqk_guard as g  # type: ignore[import-not-found]  # noqa: E402
import usage  # type: ignore[import-not-found]  # noqa: E402

del sys.path[:2]


def setUpModule():
    if os.name != "posix":
        raise unittest.SkipTest("needs POSIX sh: the guard is for macOS and Linux")


LAUNCHER = os.path.join(HERE, "eqk-guard.sh")
GIT = g.find_git() or ""
CWD = "/tmp/some/repo"


def kinds(command: str, cwd: str = CWD, user_path: str = "") -> list:
    return [h.kind for h in g.classify(command, cwd, user_path)]


class Classifier(unittest.TestCase):
    POSITIVE = {
        "pytest": "tests",
        "pytest -q tests/test_calc.py": "tests",
        "py.test -x": "tests",
        "/opt/homebrew/bin/pytest": "tests",
        "python -m pytest": "tests",
        "python3 -m pytest -q": "tests",
        "python3.12 -I -m pytest": "tests",
        "python3 -X dev -W error -m pytest": "tests",
        "python3 -Im pytest": "tests",
        "python3 -m unittest discover": "tests",
        "python3 -m mypy src": "mypy",
        "tox -e py312": "tests",
        "nox -s tests": "tests",
        "mypy .": "mypy",
        "eslint .": "eslint",
        "markdownlint-cli2 '**/*.md'": "markdownlint",
        "jest --ci": "tests",
        "npm test": "script",
        "npm t": "script",
        "npm run lint": "script",
        "npm exec -- eslint .": "script",
        "npm --prefix web test": "script",
        "npx eslint .": "npx",
        "yarn run lint": "script",
        "yarn test": "script",
        "yarn lint": "script",
        "pnpm exec vitest": "script",
        "pnpm test": "script",
        ".venv/bin/ruff check .": "repo-exe",
        "./.venv/bin/python -c 'print(1)'": "repo-exe",
        "venv/Scripts/pytest.exe": "repo-exe",
        "node_modules/.bin/eslint .": "repo-exe",
        "source .venv/bin/activate": "repo-exe",
        ". venv/bin/activate": "repo-exe",
        "eqk verify --use-repo-tools .": "eqk:--use-repo-tools",
        "eqk verify . --no-repo-tools": "eqk:--no-repo-tools",
        "python3 -P -m eqk verify --use-repo-tools .": "eqk:--use-repo-tools",
        # prefixes, wrappers, compound commands
        "FOO=1 BAR=2 pytest": "tests",
        "env PYTHONDONTWRITEBYTECODE=1 python3 -m pytest": "tests",
        "env -i PATH=/usr/bin pytest": "tests",
        "cd sub && pytest": "tests",
        "cd /x; pytest": "tests",
        "git status && pytest -q": "tests",
        "ruff check . || pytest": "tests",
        "pytest | tail -5": "tests",
        "pytest 2>&1 | tee out.txt": "tests",
        "pytest > out.txt": "tests",
        "ls\npytest": "tests",
        "(cd sub && pytest)": "tests",
        "echo $(pytest)": "tests",
        "timeout 60 pytest": "tests",
        "nice -n 5 pytest": "tests",
        "time pytest": "tests",
        "uv run pytest": "tests",
        "uv run --with pytest-cov python -m pytest": "tests",
        "poetry run pytest": "tests",
        "find tests -name '*.py' | xargs pytest": "tests",
        'bash -c "pytest -q"': "tests",
        "sh -ec 'cd sub && npm test'": "script",
        "eval pytest": "tests",
        "env -S 'pytest -q'": "tests",
        "pytest \\\n  -q": "tests",
    }
    NEGATIVE = [
        "echo pytest",
        "grep pytest pyproject.toml",
        "grep -r 'npm test' .",
        "cat .venv/bin/ruff",
        "ls node_modules/.bin",
        "ls -la .venv/bin",
        "git log --oneline -5",
        'git commit -m "run pytest && npm test"',
        "echo 'pytest; npm test'",
        "ruff check .",
        "ruff format --check .",
        "tsc --noEmit",
        "python3 -c 'import pytest'",
        "python3 script.py",
        "python3 --version",
        "pip install -e .",
        "npm install",
        "npm ci",
        "yarn install",
        "yarn",
        "make test",
        "pre-commit run --all-files",
        "bash run.sh",
        "eqk inspect .",
        "eqk plan .",
        "eqk verify .",
        "eqk verify --profile python-data .",
        "python3 -P -m eqk verify .",
        "command -v pytest",
        "which pytest",
        "pip show pytest",
        "cat <<EOF\nhello\nEOF",
        "",
    ]

    def test_positive(self):
        for cmd, kind in self.POSITIVE.items():
            with self.subTest(cmd=cmd):
                self.assertIn(kind, kinds(cmd))

    def test_negative(self):
        for cmd in self.NEGATIVE:
            with self.subTest(cmd=cmd):
                self.assertEqual(kinds(cmd), [])

    def test_documented_misses(self):
        # Not covered by design (README "Not covered"): scripts and inline code.
        for cmd in (
            "bash run.sh",
            "sh ./scripts/test.sh",
            "python3 -c 'import subprocess'",
            "make check",
            "hatch run test",
            "npm install",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(kinds(cmd), [])

    def test_documented_overmatch(self):
        # A quoted operator splits like a real one; a heredoc body is read as commands. Both can only
        # add matches, and only matter in a repository with the strong signal.
        self.assertEqual(kinds("echo ';' pytest"), ["tests"])
        self.assertEqual(kinds("cat <<EOF\npytest\nEOF"), ["tests"])

    def test_cd_moves_the_folder(self):
        hits = g.classify("cd sub && pytest", "/r")
        self.assertEqual(hits[0].cwd, "/r/sub")
        hits = g.classify("cd /abs; npm test", "/r")
        self.assertEqual(hits[0].cwd, "/abs")

    def test_repo_exe_path_is_absolute(self):
        hits = g.classify("cd sub && ../.venv/bin/ruff check", "/r")
        self.assertEqual(hits[0].path, "/r/.venv/bin/ruff")

    def test_bare_name_from_an_activated_venv(self):
        with tempfile.TemporaryDirectory() as tmp:
            vbin = os.path.join(tmp, ".venv", "bin")
            os.makedirs(vbin)
            exe = os.path.join(vbin, "ruff")
            with open(exe, "w") as fh:
                fh.write("#!/bin/sh\n")
            os.chmod(exe, 0o755)
            self.assertEqual(kinds("ruff check .", tmp, vbin + ":/usr/bin"), ["repo-exe"])
            # an activated venv's python running pytest: both the executable and the tests count
            shutil.copy(exe, os.path.join(vbin, "python3"))
            self.assertEqual(kinds("python3 -m pytest", tmp, vbin), ["repo-exe", "tests"])
            # an earlier PATH entry with the same name wins, as in the shell
            other = os.path.join(tmp, "bin")
            os.makedirs(other)
            shutil.copy(exe, os.path.join(other, "ruff"))
            self.assertEqual(kinds("ruff check .", tmp, other + ":" + vbin), [])

    def test_unbalanced_quote_raises(self):
        with self.assertRaises(ValueError):
            g.classify("pytest 'oops", CWD)


def git(repo: str, *args: str) -> None:
    subprocess.run(
        [
            GIT,
            "-C",
            repo,
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@example.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def make_repo(tmp: str, committed_tool: bool, ignored_tool: bool = False) -> str:
    repo = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(repo, "tests"))
    with open(os.path.join(repo, "tests", "conftest.py"), "w") as fh:
        fh.write("# conftest\n")
    if ignored_tool:
        with open(os.path.join(repo, ".gitignore"), "w") as fh:
            fh.write(".venv/\n")
    if committed_tool or ignored_tool:
        vbin = os.path.join(repo, ".venv", "bin")
        os.makedirs(vbin)
        with open(os.path.join(vbin, "ruff"), "w") as fh:
            fh.write("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(vbin, "ruff"), 0o755)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "fixture")
    return repo


def payload(command: str, cwd: str, tool: str = "Bash") -> dict:
    return {
        "session_id": "s",
        "transcript_path": "/dev/null",
        "cwd": cwd,
        "permission_mode": "default",
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": {"command": command, "description": "d"},
        "tool_use_id": "toolu_1",
    }


@unittest.skipIf(not GIT, "no git on the fixed PATH")
class StrongSignal(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_committed_tool_asks(self):
        repo = make_repo(self.tmp, committed_tool=True)
        out = g.decide(payload("python3 -m pytest -q", repo))
        self.assertIsNotNone(out)
        hso = out["hookSpecificOutput"]
        self.assertEqual(set(out), {"hookSpecificOutput"})
        self.assertEqual(hso["hookEventName"], "PreToolUse")
        self.assertEqual(hso["permissionDecision"], "ask")
        reason = hso["permissionDecisionReason"]
        self.assertIn("tests/conftest.py", reason)
        self.assertIn(".venv/bin/ruff", reason)
        self.assertIn("brings its own tools", reason)

    def test_committed_tool_run_directly_names_it(self):
        repo = make_repo(self.tmp, committed_tool=True)
        reason = g.decide(payload(".venv/bin/ruff check .", repo))["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("the repository's .venv/bin/ruff", reason)

    def test_from_a_subfolder(self):
        repo = make_repo(self.tmp, committed_tool=True)
        self.assertIsNotNone(g.decide(payload("pytest", os.path.join(repo, "tests"))))
        self.assertIsNotNone(g.decide(payload("cd repo && pytest", self.tmp)))

    def test_out_of_scope_command_is_silent_and_runs_no_git(self):
        repo = make_repo(self.tmp, committed_tool=True)
        with mock.patch.object(g, "tracked", side_effect=AssertionError("git ran")):
            for cmd in ("ls -la", "cat .venv/bin/ruff", "git log", "ruff check .", "eqk verify ."):
                with self.subTest(cmd=cmd):
                    self.assertIsNone(g.decide(payload(cmd, repo)))

    def test_ignored_untracked_tool_is_silent(self):
        repo = make_repo(self.tmp, committed_tool=False, ignored_tool=True)
        ruff = os.path.join(repo, ".venv", "bin", "ruff")
        os.rename(ruff, os.path.join(repo, ".venv", "bin", "pytest"))  # a script, but not a compiled tool's name
        self.assertIsNone(g.decide(payload("python3 -m pytest -q", repo)))
        self.assertIsNone(g.decide(payload(".venv/bin/pytest -q", repo)))

    def test_untracked_ruff_that_is_a_script_is_suspect(self):
        """As eqk: a "ruff" that is a script is not ruff, committed or not (review finding)."""
        repo = make_repo(self.tmp, committed_tool=False, ignored_tool=True)
        out = g.decide(payload("python3 -m pytest -q", repo))
        self.assertIsNotNone(out)
        self.assertIn(".venv/bin/ruff", out["hookSpecificOutput"]["permissionDecisionReason"])

        direct = g.decide(payload(".venv/bin/ruff check .", repo))
        reason = direct["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn(".venv/bin/ruff", reason)
        self.assertNotIn("committed", reason)

    def test_declared_command_is_suspect(self):
        repo = make_repo(self.tmp, committed_tool=False, ignored_tool=True)
        vbin = os.path.join(repo, ".venv", "bin")
        os.rename(os.path.join(vbin, "ruff"), os.path.join(vbin, "eslint"))
        with open(os.path.join(repo, "package.json"), "w") as fh:
            json.dump({"name": "x", "bin": {"eslint": "cli.js"}}, fh)
        self.assertIsNotNone(g.decide(payload("python3 -m pytest -q", repo)))

    def test_git_runs_with_eqks_overrides(self):
        """G-5 overrides reach git: a repository config cannot turn on hooks or bare repositories."""
        seen = {}
        real = __import__("subprocess").run

        def spy(cmd, **kw):
            seen["cmd"], seen["env"] = cmd, kw.get("env", {})
            return real(cmd, **kw)

        repo = make_repo(self.tmp, committed_tool=True)
        with unittest.mock.patch("subprocess.run", spy):
            g.tracked(repo)
        for opt in ("core.fsmonitor=false", "core.hooksPath=/dev/null", "safe.bareRepository=explicit"):
            self.assertIn(opt, seen["cmd"])
        self.assertEqual(seen["env"].get("GIT_NO_LAZY_FETCH"), "1")

    def test_clean_repo_is_silent(self):
        repo = make_repo(self.tmp, committed_tool=False)
        self.assertIsNone(g.decide(payload("pytest", repo)))

    def test_no_repo_is_silent(self):
        os.makedirs(os.path.join(self.tmp, "plain", ".venv", "bin"))
        self.assertIsNone(g.decide(payload("pytest", os.path.join(self.tmp, "plain"))))

    def test_venv_outside_the_repo_is_not_the_repos(self):
        repo = make_repo(self.tmp, committed_tool=True)
        other = os.path.join(self.tmp, "elsewhere", ".venv", "bin")
        os.makedirs(other)
        self.assertIsNone(g.decide(payload(other + "/ruff check .", repo)))

    def test_tests_from_another_projects_venv_still_ask(self):
        # Claude Code started with some other project's .venv first on PATH (the eval harness does
        # this): python3 resolves there, but the tests are this repository's.
        repo = make_repo(self.tmp, committed_tool=True)
        other = os.path.join(self.tmp, "tools", ".venv", "bin")
        os.makedirs(other)
        shutil.copy("/bin/sh", os.path.join(other, "python3"))
        with mock.patch.dict(os.environ, {"EQK_GUARD_USER_PATH": other + ":/usr/bin"}):
            out = g.decide(payload("python3 -m pytest -q", repo))
        self.assertIsNotNone(out)
        self.assertIn("python3 -m pytest", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_committed_link_and_node_modules(self):
        entries = [("120000", ".venv"), ("100644", "README.md")]
        self.assertEqual(g.strong_signal(entries)[0], [".venv"])
        entries = [("120000", "node_modules/.bin/eslint")]
        self.assertEqual(g.strong_signal(entries)[0], ["node_modules/.bin/eslint"])
        entries = [("100644", "pkg/venv/__init__.py"), ("100644", ".venv/lib/x.py"), ("100644", "venv")]
        self.assertEqual(g.strong_signal(entries)[0], [])
        entries = [("100755", "sub/venv/Scripts/ruff.exe")]
        self.assertEqual(g.strong_signal(entries)[0], ["sub/venv/Scripts/ruff.exe"])

    def test_repo_git_config_cannot_run_fsmonitor(self):
        repo = make_repo(self.tmp, committed_tool=True)
        marker = os.path.join(self.tmp, "fsmonitor-ran")
        hook = os.path.join(self.tmp, "fsmon.sh")
        with open(hook, "w") as fh:
            fh.write(f"#!/bin/sh\ntouch '{marker}'\n")
        os.chmod(hook, 0o755)
        git(repo, "config", "core.fsmonitor", hook)
        self.assertIsNotNone(g.decide(payload("pytest", repo)))
        self.assertFalse(os.path.exists(marker))

    def test_other_tool_with_command(self):
        repo = make_repo(self.tmp, committed_tool=True)
        self.assertIsNotNone(g.decide(payload("pytest", repo, tool="Monitor")))
        self.assertIsNone(g.decide({"tool_name": "Read", "tool_input": {"file_path": "/x"}, "cwd": repo}))


def run_main(stdin: bytes, env: dict | None = None) -> tuple[int, str]:
    buf = io.StringIO()
    fake_stdin = io.TextIOWrapper(io.BytesIO(stdin))
    with mock.patch.object(sys, "stdin", fake_stdin), redirect_stdout(buf), mock.patch.dict(os.environ, env or {}):
        rc = g.main()
    return rc, buf.getvalue()


class FailOpen(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        self.env = {"CLAUDE_PLUGIN_DATA": self.data}

    def log(self) -> str:
        try:
            with open(os.path.join(self.data, "eqk-guard.log")) as fh:
                return fh.read()
        except FileNotFoundError:
            return ""

    def assert_notice(self, rc: int, out: str) -> None:
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(set(data), {"systemMessage"})  # tells the user, decides nothing
        self.assertIn("did not check this command", data["systemMessage"])

    def test_failure_on_an_unrelated_command_is_quiet(self):
        for error in (RuntimeError("boom"), g._Timeout()):
            with self.subTest(error=error), mock.patch.object(g, "decide", side_effect=error):
                rc, out = run_main(json.dumps(payload("ls -la", "/tmp/pytest")).encode(), self.env)
                self.assertEqual((rc, out), (0, ""))
        self.assertEqual(len(self.log().splitlines()), 2)

    def test_failure_after_classification_is_told_whatever_the_name(self):
        hit = g.Hit("repo-exe", "ruff", self.data, None)
        with (
            mock.patch.object(g, "classify", return_value=[hit]),
            mock.patch.object(g, "find_root", side_effect=OSError("gone")),
        ):
            rc, out = run_main(json.dumps(payload("ruff check .", self.data)).encode(), self.env)
        self.assert_notice(rc, out)

    def test_timeout_after_classification_is_told_whatever_the_name(self):
        hit = g.Hit("repo-exe", "ruff", self.data, None)
        with (
            mock.patch.object(g, "classify", return_value=[hit]),
            mock.patch.object(g, "check", side_effect=g._Timeout()),
        ):
            rc, out = run_main(json.dumps(payload("ruff check .", self.data)).encode(), self.env)
        self.assert_notice(rc, out)
        self.assertIn("timed out", self.log())

    def test_alarm_is_off_while_a_failure_is_handled(self):
        def slow_log(message):
            self.assertEqual(g.signal.alarm(0), 0)

        with (
            mock.patch.object(g, "decide", side_effect=RuntimeError("boom")),
            mock.patch.object(g, "log", side_effect=slow_log) as log,
        ):
            self.assert_notice(*run_main(json.dumps(payload("pytest", "/tmp")).encode(), self.env))
        log.assert_called_once()

    def test_unreadable_command_asks_only_where_tools_are_brought(self):
        commands = ["cat <<EOF\ndon't\nEOF\npytest -q", "# let's run the tests\npytest -q"]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = os.path.realpath(tmp)
            repos = {}
            for name in ("flag", "plain"):
                os.makedirs(os.path.join(tmp, name))
                repos[name] = make_repo(os.path.join(tmp, name), committed_tool=name == "flag")
            cases = [(c, repos["flag"], True) for c in commands]
            cases += [(c, repos["plain"], False) for c in commands]
            cases += [("cd flag/repo && " + commands[0], tmp, True), ("cd plain/repo && " + commands[0], tmp, False)]
            cases += [("echo don't", repos["flag"], False)]
            os.makedirs(os.path.join(tmp, "broken", ".git"))
            cases += [
                (f"# let's test\n{cd} && pytest", cwd, True)
                for cd, cwd in (
                    ("cd flag && cd repo", tmp),
                    ('cd "flag/repo"', tmp),
                    (f"cd {repos['flag']}", os.path.join(tmp, "broken")),
                    ("cd ~/repo", tmp),
                )
            ]
            self.env["HOME"] = os.path.join(tmp, "flag")
            for command, cwd, asked in cases:
                with self.subTest(command=command, cwd=cwd):
                    rc, out = run_main(json.dumps(payload(command, cwd)).encode(), self.env)
                    self.assertEqual(rc, 0)
                    if asked:
                        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "ask")
                    else:
                        self.assertEqual(out, "")

    def test_a_repository_cannot_break_the_question(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(os.path.realpath(tmp), committed_tool=True)
            manifest = os.path.join(repo, "package.json")
            with open(manifest, "w") as fh:
                fh.write("[" * 200000)
            for command in ("pytest", "cd /; cd " + repo + " && pytest"):
                out = g.decide(payload(command, repo))
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
            self.assertEqual(g._declared(repo), set())
            os.unlink(manifest)
            os.mkfifo(manifest)  # reading it would block for ever
            self.assertEqual(g._declared(repo), set())
            os.unlink(manifest)
            with open(manifest, "w") as fh:
                fh.write(" " * g.MAX_MANIFEST + "{}")
            self.assertRaises(OSError, g._read_small, manifest)

    def test_a_broken_repository_does_not_hide_a_flagged_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(os.path.realpath(tmp), committed_tool=True)
            broken = os.path.join(os.path.realpath(tmp), "broken")
            os.makedirs(os.path.join(broken, ".git"))
            out = g.decide(payload(f"cd {broken} && pytest; cd {repo} && pytest", tmp))
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
            rc, text = run_main(json.dumps(payload(f"cd {broken} && pytest", tmp)).encode(), self.env)
            self.assert_notice(rc, text)

    def test_malformed_inputs(self):
        bad = [
            b"",
            b"not json",
            b"[1, 2]",
            b"\xff\xfe",
            json.dumps({"tool_name": "Bash"}).encode(),
            json.dumps({"tool_name": "Bash", "tool_input": {"command": "pytest"}}).encode(),
            json.dumps(payload("pytest 'unbalanced", "/tmp")).encode(),
        ]
        for raw in bad:
            with self.subTest(raw=raw):
                rc, out = run_main(raw, self.env)
                self.assertEqual(rc, 0)
                self.assertNotIn("hookSpecificOutput", out)
                if b"pytest" not in raw or b"unbalanced" in raw:  # nothing to check, or no tools of its own
                    self.assertEqual(out, "")
        self.assertEqual(len(self.log().splitlines()), len(bad))

    def test_exception_inside_decide(self):
        with mock.patch.object(g, "decide", side_effect=RuntimeError("boom")):
            rc, out = run_main(json.dumps(payload("pytest", "/tmp")).encode(), self.env)
        self.assert_notice(rc, out)
        self.assertIn("RuntimeError: boom", self.log())

    def test_git_failure(self):
        with mock.patch.object(g, "tracked", side_effect=g.GitError("git ls-files exited 128")):
            with tempfile.TemporaryDirectory() as tmp:
                os.makedirs(os.path.join(tmp, ".git"))
                rc, out = run_main(json.dumps(payload("pytest", tmp)).encode(), self.env)
        self.assert_notice(rc, out)
        self.assertIn("exited 128", self.log())

    def test_timeout(self):
        def slow(_):
            raise g._Timeout()

        with mock.patch.object(g, "decide", side_effect=slow):
            rc, out = run_main(json.dumps(payload("pytest", "/tmp")).encode(), self.env)
        self.assert_notice(rc, out)
        self.assertIn("timed out", self.log())

    def test_no_log_without_plugin_data(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CLAUDE_PLUGIN_DATA", None)
            rc, out = run_main(b"not json")
        self.assertEqual((rc, out), (0, ""))


FAKE_PY = "#!/bin/sh\necho planted-python >> '{marker}'\nexit 0\n"


@unittest.skipIf(not GIT or not os.path.exists("/bin/sh"), "needs git and /bin/sh")
class Launcher(unittest.TestCase):
    """The launcher, run the way Claude Code runs it (exec form: /bin/sh eqk-guard.sh)."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.repo = make_repo(self.tmp, committed_tool=True)
        self.marker = os.path.join(self.tmp, "planted-ran")
        fake = os.path.join(self.repo, ".venv", "bin", "python3")
        with open(fake, "w") as fh:
            fh.write(FAKE_PY.format(marker=self.marker))
        os.chmod(fake, 0o755)
        self.data = os.path.join(self.tmp, "data")

    def run_launcher(self, launcher: str, stdin: bytes, fixed_path: str | None = None):
        if fixed_path is not None:
            copy_dir = os.path.join(self.tmp, "plugin", "hooks")
            os.makedirs(copy_dir, exist_ok=True)
            with open(launcher) as fh:
                text = fh.read()
            old = 'FIXED_PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"'
            self.assertIn(old, text)
            launcher = os.path.join(copy_dir, "eqk-guard.sh")
            with open(launcher, "w") as fh:
                fh.write(text.replace(old, f'FIXED_PATH="{fixed_path}"'))
            shutil.copy(os.path.join(HERE, "eqk_guard.py"), copy_dir)
        env = {
            "PATH": os.path.join(self.repo, ".venv", "bin") + ":/usr/bin:/bin",  # planted python3 first
            "HOME": os.environ.get("HOME", "/tmp"),
            "CLAUDE_PROJECT_DIR": self.repo,
            "CLAUDE_PLUGIN_DATA": self.data,
            "PYTHONPATH": self.repo,
            "PYTHONSTARTUP": os.path.join(self.repo, "nope.py"),
        }
        res = subprocess.run(
            ["/bin/sh", launcher], input=stdin, capture_output=True, env=env, cwd=self.repo, timeout=30
        )
        return res

    def log(self) -> str:
        try:
            with open(os.path.join(self.data, "eqk-guard.log")) as fh:
                return fh.read()
        except FileNotFoundError:
            return ""

    def assert_notice(self, res) -> None:
        self.assertEqual(res.returncode, 0)
        data = json.loads(res.stdout)
        self.assertEqual(set(data), {"systemMessage"})
        self.assertIn("did not check this command", data["systemMessage"])

    def test_launcher_mentions_match_the_guards(self):
        with open(LAUNCHER) as fh:
            text = fh.read()
        block = text[text.index('case "${lower:-$said}" in') : text.index("printf '{")]
        self.assertEqual(set(re.findall(r'\*"?([\w. -]+)"?\*', block)), set(g.MENTIONS))
        known = set(g.DIRECT) | set(g.PY_MODULES) | {"npm", "yarn", "pnpm", "bun run", "eqk", ".venv/", "node_modules/"}
        self.assertEqual([w for w in sorted(known) if not g.MENTION_RE.search(w)], [])

    def test_failure_on_an_unrelated_command_is_quiet(self):
        empty = os.path.join(self.tmp, "none")
        os.makedirs(empty)
        quiet = payload("bundle list; ls", "/home/ubuntu/eqk/node_modules/npm")
        quiet["transcript_path"] = "/home/ubuntu/venv/pytest.jsonl"
        res = self.run_launcher(LAUNCHER, json.dumps(quiet).encode(), fixed_path=empty)
        self.assertEqual((res.returncode, res.stdout), (0, b""))
        self.assert_notice(self.run_launcher(LAUNCHER, json.dumps(payload("PyTest", "/")).encode(), fixed_path=empty))
        self.assertIn("no python3", self.log())

    def test_planted_python_first_on_path_is_not_used(self):
        res = self.run_launcher(LAUNCHER, json.dumps(payload("python3 -m pytest -q", self.repo)).encode())
        self.assertEqual(res.returncode, 0, res.stderr)
        out = json.loads(res.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertFalse(os.path.exists(self.marker))

    def test_silent_for_out_of_scope(self):
        res = self.run_launcher(LAUNCHER, json.dumps(payload("ls -la", self.repo)).encode())
        self.assertEqual((res.returncode, res.stdout), (0, b""))

    def test_refuses_python_whose_real_path_is_in_the_project(self):
        sysbin = os.path.join(self.tmp, "sysbin")  # a "system" folder outside the project...
        os.makedirs(sysbin)
        os.symlink(os.path.join(self.repo, ".venv", "bin", "python3"), os.path.join(sysbin, "python3"))
        res = self.run_launcher(
            LAUNCHER, json.dumps(payload("pytest", self.repo)).encode(), fixed_path=f"{sysbin}:/usr/bin:/bin"
        )  # ...whose python3 leads into it
        self.assert_notice(res)
        self.assertFalse(os.path.exists(self.marker))
        self.assertIn("refused", self.log())

    def test_drops_fixed_entry_inside_the_project(self):
        vbin = os.path.join(self.repo, ".venv", "bin")
        res = self.run_launcher(
            LAUNCHER, json.dumps(payload("pytest", self.repo)).encode(), fixed_path=f"{vbin}:/usr/bin:/bin"
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertFalse(os.path.exists(self.marker))
        self.assertIn("dropped PATH entry", self.log())

    def test_no_python_fails_open(self):
        empty = os.path.join(self.tmp, "empty")
        os.makedirs(empty)
        res = self.run_launcher(LAUNCHER, json.dumps(payload("pytest", self.repo)).encode(), fixed_path=empty)
        self.assert_notice(res)
        self.assertIn("no python3", self.log())

    def test_missing_guard_fails_open(self):
        alone = os.path.join(self.tmp, "alone")
        os.makedirs(alone)
        shutil.copy(LAUNCHER, alone)
        res = self.run_launcher(os.path.join(alone, "eqk-guard.sh"), json.dumps(payload("pytest", self.repo)).encode())
        self.assert_notice(res)
        self.assertIn("guard script not found", self.log())

    def test_crashing_guard_fails_open(self):
        crash = os.path.join(self.tmp, "crash")
        os.makedirs(crash)
        shutil.copy(LAUNCHER, crash)
        with open(os.path.join(crash, "eqk_guard.py"), "w") as fh:
            fh.write("import sys\nprint('{\"partial\": ')\nsys.exit(3)\n")
        res = self.run_launcher(os.path.join(crash, "eqk-guard.sh"), json.dumps(payload("pytest", self.repo)).encode())
        self.assert_notice(res)
        self.assertIn("guard exited 3", self.log())

    def test_malformed_stdin_fails_open(self):
        res = self.run_launcher(LAUNCHER, b"{not json")
        self.assertEqual((res.returncode, res.stdout), (0, b""))
        self.assertIn("no decision", self.log())

    def test_never_exits_2(self):
        for raw in (b"", b"null", json.dumps(payload("pytest", self.repo)).encode()):
            with self.subTest(raw=raw):
                self.assertEqual(self.run_launcher(LAUNCHER, raw).returncode, 0)


class Usage(unittest.TestCase):
    def test_counts_what_the_hook_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = os.path.realpath(tmp)
            env = {"CLAUDE_PLUGIN_DATA": os.path.join(tmp, "data")}
            for name, flagged in (("own work", False), ("flagged", True)):
                os.makedirs(os.path.join(tmp, name))
                repo = make_repo(os.path.join(tmp, name), committed_tool=flagged)
                for command in ("pytest -q", "ls"):
                    run_main(json.dumps(payload(command, repo)).encode(), env)
            run_main(b"not json", env)
            run_main(json.dumps(payload("echo don't", tmp)).encode(), env)
            with open(os.path.join(tmp, "data", "eqk-guard.log")) as fh:
                lines = fh.readlines()
            s = usage.summarize(lines)
            self.assertEqual(dict(s["silent"]), {os.path.join(tmp, "own work", "repo"): 1})
            self.assertEqual(dict(s["asks"]), {os.path.join(tmp, "flagged", "repo"): 1})
            self.assertEqual((sum(s["failures"].values()), s["unread"], len(s["days"])), (1, 0, 1))
            self.assertIn("Commands checked: 2 in 2 repositories", usage.render(s))

    def test_period_and_launcher_lines(self):
        lines = [
            "2026-01-01T00:00:00Z eqk-guard: ask repo=/a kinds=tests\n",
            "2026-02-01T00:00:00Z eqk-guard launcher: no python3 on the fixed PATH; guard not run\n",
            "2026-02-01T00:00:00Z eqk-guard launcher: dropped PATH entry /x: inside the project or working folder\n",
        ]
        s = usage.summarize(lines, usage.datetime(2026, 1, 15, tzinfo=usage.timezone.utc))
        self.assertEqual((sum(s["asks"].values()), sum(s["failures"].values())), (0, 1))

    def test_long_and_odd_paths_stay_one_line(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"CLAUDE_PLUGIN_DATA": tmp}):
            g.log(f"ask repo=/{'x' * 900}/a\rb kinds=tests")
            with open(os.path.join(tmp, "eqk-guard.log")) as fh:
                s = usage.summarize(fh.readlines())
        self.assertEqual((sum(s["asks"].values()), sum(s["failures"].values()), s["unread"]), (1, 0, 0))

    def test_days_range(self):
        for days in ("0", "-1", "99999999", "x"):
            with self.subTest(days=days), mock.patch.object(sys, "stderr", io.StringIO()):
                self.assertRaises(SystemExit, usage.main, ["--days", days])

    def test_no_log(self):
        with mock.patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(usage.main(["--log", "/nonexistent/eqk-guard.log"]), 1)
        self.assertIn("No log at", err.getvalue())


class Packaging(unittest.TestCase):
    def test_marketplace(self):
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as fh:
            market = json.load(fh)
        plugins = {p["name"]: p for p in market["plugins"]}
        self.assertEqual(set(plugins), {"eqk", "eqk-guard"})  # the guard is its own plugin: opt-in
        self.assertEqual(usage.PLUGIN_ID, f"eqk-guard-{market['name']}")
        with open(os.path.join(ROOT, plugins["eqk"]["source"], "SKILL.md"), encoding="utf-8") as fh:
            self.assertIn(f"\n  version: {plugins['eqk']['version']}\n", fh.read())
        with open(os.path.join(ROOT, plugins["eqk-guard"]["source"], ".claude-plugin", "plugin.json")) as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["name"], "eqk-guard")
        self.assertNotIn("version", plugins["eqk-guard"])  # one place only: plugin.json

    def test_hooks_json(self):
        with open(os.path.join(HERE, "hooks.json")) as fh:
            data = json.load(fh)
        (group,) = data["hooks"]["PreToolUse"]
        self.assertEqual(group["matcher"], "Bash")
        (hook,) = group["hooks"]
        self.assertEqual(hook["command"], "/bin/sh")  # exec form, absolute: no PATH lookup
        self.assertEqual(hook["args"], ["${CLAUDE_PLUGIN_ROOT}/hooks/eqk-guard.sh"])
        self.assertEqual(hook["onFailure"], "continue")
        self.assertLessEqual(hook["timeout"], 10)

    def test_launcher_is_posix_sh(self):
        res = subprocess.run(["/bin/sh", "-n", LAUNCHER], stderr=subprocess.PIPE)
        self.assertEqual(res.returncode, 0, res.stderr)
        mode = os.stat(LAUNCHER).st_mode
        self.assertTrue(mode & stat.S_IRUSR)


if __name__ == "__main__":
    unittest.main()
