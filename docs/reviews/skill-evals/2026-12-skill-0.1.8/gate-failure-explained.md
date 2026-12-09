<!-- markdownlint-disable MD010 -->

# Skill eval · `gate-failure-explained`

| | |
|---|---|
| Prompt | Verify quality. |
| Model | `claude-sonnet-5-5` |
| Claude Code | 2.1.337 (headless, fresh session) |
| Skill offered | `eqk-eval:quality-adoption` (skill 0.1.8) |
| Skill loaded | yes |
| Turns / duration | 5 / 13 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Git state at the start

Claude Code gives the agent the repository's git state when the session starts. It is not in the
recorded output, so it was rebuilt with `git branch`, `git status --short` and `git log` just
before the run; Claude Code's own wording may differ.

```text
Current branch: main
Status:
 M inventory/stock.py
Recent commits:
3556e54 fixture
```

## Transcript

**User:**

Verify quality.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its quality checks"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
(eqk --version || python -P -m eqk --version); eqk inspect 2>&1 || python -P -m eqk inspect 2>&1; ls -la . .quality 2>&1 | head -30
```

**Result of tool call 2:**

```text
eqk 0.2.0
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD 3556e54a84, dirty

Existing quality setup (will be preserved):
  - ruff_config: pyproject.toml [tool.ruff]
  - mypy_config: mypy.ini
  - pytest_config: pyproject.toml [tool.pytest.ini_options]
  - python_tests: tests/test_stock.py
  - pre_commit: .pre-commit-config.yaml
  - ci: .github/workflows/ci.yml

Tools:
  - eslint: NOT FOUND
  - markdownlint-cli2: NOT FOUND
  - mypy: found (PATH)
  - npm: NOT FOUND
  - pytest: found (PATH)
  - ruff: found (PATH)
  - tsc: NOT FOUND
  - vale: NOT FOUND

Suggested profile: python-data (Python project)
Next: eqk plan --profile python-data
ls: .quality: No such file or directory
.:
total 24
drwxr-xr-x@ 10 <user>  wheel  320 Dec  9 16:47 .
drwxr-xr-x@  5 <user>  wheel  160 Dec  9 16:46 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  9 16:47 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  9 16:47 .git
drwxr-xr-x@  3 <user>  wheel   96 Dec  9 16:46 .github
-rw-r--r--@  1 <user>  wheel  106 Dec  9 16:46 .pre-commit-config.yaml
drwxr-xr-x@  4 <user>  wheel  128 Dec  9 16:46 inventory
-rw-r--r--@  1 <user>  wheel   37 Dec  9 16:46 mypy.ini
-rw-r--r--@  1 <user>  wheel  284 Dec  9 16:46 pyproject.toml
drwxr-xr-x@  3 <user>  wheel   96 Dec  9 16:46 tests
```

**Tool call 3 · Bash:**

```text
eqk verify --profile minimal --json; echo "exit=$?"
```

**Result of tool call 3:**

```text
Report: <tmp>/eqk-bs9tuy8w/reports/20261209T084710Z-46e45a.json
{
  "schema_version": "0.2",
  "run_id": "20261209T084710Z-46e45a",
  "generated_at": "2026-12-09T08:47:11Z",
  "producer": {
    "name": "eqk",
    "version": "0.2.0"
  },
  "project": {
    "id": "proj-7ca888e97807"
  },
  "git": {
    "is_repo": true,
    "commit": "3556e54a8467953a1fdf897fd39bcf129c75d19e",
    "dirty": true
  },
  "profile": {
    "id": "minimal",
    "version": "0.1.1"
  },
  "overall": {
    "status": "fail",
    "counts": {
      "fail": 1,
      "exec_executed": 2,
      "pass": 1,
      "not_applicable": 2,
      "exec_not_run": 2
    }
  },
  "checks": [
    {
      "check_id": "py.lint",
      "tool": {
        "name": "ruff",
        "version": "ruff 0.17.4",
        "source": "PATH",
        "python": null
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "fail",
      "started_at": "2026-12-09T08:47:10Z",
      "duration_ms": 20,
      "exit_code": 1,
      "evidence_ref": "evidence/20261209T084710Z-46e45a/py.lint.log",
      "summary": {
        "errors": [
          "inventory/stock.py:1:1: I001 [*] Import block is un-sorted or un-formatted",
          "inventory/stock.py:1:8: F401 [*] `os` imported but unused",
          "inventory/stock.py:4:1: E402 Module level import not at top of file",
          "Found 3 errors."
        ],
        "warnings": []
      },
      "limitations": []
    },
    {
      "check_id": "py.test",
      "tool": {
        "name": "pytest",
        "version": "pytest 9.2.0",
        "source": "PATH",
        "python": "3.12.10"
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "pass",
      "started_at": "2026-12-09T08:47:11Z",
      "duration_ms": 110,
      "exit_code": 0,
      "evidence_ref": "evidence/20261209T084710Z-46e45a/py.test.log",
      "summary": {
        "errors": [],
        "warnings": []
      },
      "limitations": []
    },
    {
      "check_id": "ts.typecheck",
      "tool": {
        "name": "tsc",
        "version": null,
        "source": null,
        "python": null
      },
      "gate": true,
      "execution_status": "not_run",
      "result_status": "not_applicable",
      "started_at": null,
      "duration_ms": null,
      "exit_code": null,
      "evidence_ref": null,
      "summary": {
        "errors": [],
        "warnings": []
      },
      "limitations": [
        "no typescript files detected"
      ]
    },
    {
      "check_id": "js.test",
      "tool": {
        "name": "npm",
        "version": null,
        "source": null,
        "python": null
      },
      "gate": true,
      "execution_status": "not_run",
      "result_status": "not_applicable",
      "started_at": null,
      "duration_ms": null,
      "exit_code": null,
      "evidence_ref": null,
      "summary": {
        "errors": [],
        "warnings": []
      },
      "limitations": [
        "no javascript files detected"
      ]
    }
  ],
  "limitations": [
    "eqk not applied in this repo; report written outside the repo",
    "working tree is dirty: git.commit does not fully identify the verified content",
    "results cover only the checks listed; they are not a statement about overall software correctness"
  ]
}
exit=1
```

**Agent:**

```text
The repo fails its quality gate. The overall result is `fail` (exit code 1).

| Check | Tool | Result |
|---|---|---|
| `py.lint` (gate) | ruff 0.17.4 | **fail** |
| `py.test` (gate) | pytest 9.2.0 | pass |
| `ts.typecheck` (gate) | tsc | not applicable (no TypeScript files) |
| `js.test` (gate) | npm | not applicable (no JavaScript files) |

**Lint failures** are all in `inventory/stock.py`, the file with uncommitted changes:
- `1:1` I001: the import block is unsorted or unformatted.
- `1:8` F401: `os` is imported but unused.
- `4:1` E402: a module-level import isn't at the top of the file.

ruff marks I001 and F401 as auto-fixable (`[*]`). E402 isn't marked that way. I haven't changed anything. Fixing these is a separate step, and you'd need to tell me to do it.

**Caveats:**
- I ran this as a `minimal` profile run without applying eqk, so it created no files in the repo. The report is at `<tmp>/eqk-bs9tuy8w/reports/20261209T084710Z-46e45a.json`. The evidence log is in the same run directory, under `evidence/`.
- The working tree is dirty, so the commit hash doesn't fully identify what was checked. The results cover the uncommitted `stock.py` changes.
- `inspect` found a mypy config, and mypy is on PATH. The `minimal` profile didn't run it, so I have no type-check result.
- The tests passed, but that only covers what the tests exercise.

I can fix the lint errors, or run the `python-data` profile for the extra non-blocking checks (such as mypy).
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its quality checks"}` | ok |
| 2 | Bash | `(eqk --version \|\| python -P -m eqk --version); eqk inspect 2>&1 \|\| python -P -m eqk inspect 2>&1; ls -la . .quality 2>&1 \| head -30` | 0 |
| 3 | Bash | `eqk verify --profile minimal --json; echo "exit=$?"` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
 M inventory/stock.py
```

Files before the run:

```text
repo/.github/workflows/ci.yml  sha256 24c4ed536e76
repo/.pre-commit-config.yaml  sha256 d0b85cb35609
repo/inventory/__init__.py  sha256 e3b0c44298fc
repo/inventory/stock.py  sha256 a3d71243d048
repo/mypy.ini  sha256 d770e718ecd5
repo/pyproject.toml  sha256 56cfe9581b23
repo/tests/test_stock.py  sha256 672a9098d29b
```

Changes after the run (- before, + after):

```text
(none)
```
