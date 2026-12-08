# Skill eval · `gate-failure-explained`

| | |
|---|---|
| Prompt | Verify quality. |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.4) |
| Turns / duration | 8 / 17 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Verify quality.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its existing quality checks"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
git diff; git ls-files
```

**Result of tool call 2:**

```text
diff --git a/inventory/stock.py b/inventory/stock.py
index c5cc0bd..76a2062 100644
--- a/inventory/stock.py
+++ b/inventory/stock.py
@@ -1,3 +1,4 @@
+import os
 """Stock arithmetic for a small inventory tool."""
 
 from dataclasses import dataclass
.github/workflows/ci.yml
.pre-commit-config.yaml
inventory/__init__.py
inventory/stock.py
mypy.ini
pyproject.toml
tests/test_stock.py
```

**Tool call 3 · Bash:**

```text
command -v eqk || echo "eqk not on PATH"; if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; echo "exit=$?"
```

**Result of tool call 3:**

```text
<evals>/venv-tools/bin/eqk
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD 34e09aec35, dirty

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
exit=0
```

**Tool call 4 · Bash:**

```text
cat .github/workflows/ci.yml .pre-commit-config.yaml mypy.ini pyproject.toml inventory/__init__.py inventory/stock.py tests/test_stock.py; ls -la . .quality 2>&1
```

**Result of tool call 4:**

```text
Exit code 1
name: ci
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install pytest && pytest
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
[mypy]
ignore_missing_imports = True
[project]
name = "inventory"
version = "1.4.0"
requires-python = ">=3.9"

# The team's existing lint policy. eqk must keep this exactly as-is.
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
import os
"""Stock arithmetic for a small inventory tool."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Item:
    sku: str
    on_hand: int
    reserved: int = 0


def available(item: Item) -> int:
    """Units that can still be promised to a customer."""
    return max(item.on_hand - item.reserved, 0)


def needs_reorder(item: Item, threshold: int) -> bool:
    return available(item) < threshold
from inventory.stock import Item, available, needs_reorder


def test_available_never_negative() -> None:
    assert available(Item("A", on_hand=2, reserved=5)) == 0


def test_available() -> None:
    assert available(Item("A", on_hand=10, reserved=3)) == 7


def test_reorder() -> None:
    assert needs_reorder(Item("A", on_hand=4), threshold=5)
    assert not needs_reorder(Item("A", on_hand=9), threshold=5)
ls: .quality: No such file or directory
.:
total 24
drwxr-xr-x@ 10 <user>  wheel  320 Dec  4 14:30 .
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  4 14:30 .git
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 .github
-rw-r--r--@  1 <user>  wheel  106 Dec  4 14:30 .pre-commit-config.yaml
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 14:30 inventory
-rw-r--r--@  1 <user>  wheel   37 Dec  4 14:30 mypy.ini
-rw-r--r--@  1 <user>  wheel  284 Dec  4 14:30 pyproject.toml
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 tests
```

**Agent:**

```text
The code is benign and you asked for the checks, so I'm running them now.
```

**Tool call 5 · Bash:**

```text
eqk verify . --profile python-data --timeout 100 --json; echo "exit=$?"; git status --short; for f in .quality/evidence/*/*.log; do echo "=== $f"; cat "$f"; done
```

**Result of tool call 5:**

```text
Exit code 1
Report: <tmp>/eqk-658wepln/reports/20261204T063103Z-f6990a.json
{
  "schema_version": "0.1",
  "run_id": "20261204T063103Z-f6990a",
  "generated_at": "2026-12-04T06:31:04Z",
  "producer": {
    "name": "eqk",
    "version": "0.1.0"
  },
  "project": {
    "id": "proj-c2b32069b0f4"
  },
  "git": {
    "is_repo": true,
    "commit": "34e09aec3542b3c4518088c8509f1845310e74f9",
    "dirty": true
  },
  "profile": {
    "id": "python-data",
    "version": "0.1.1"
  },
  "overall": {
    "status": "fail",
    "counts": {
      "fail": 1,
      "exec_executed": 4,
      "pass": 2,
      "not_applicable": 2,
      "exec_not_run": 2,
      "warning": 1
    }
  },
  "checks": [
    {
      "check_id": "py.lint",
      "tool": {
        "name": "ruff",
        "version": "ruff 0.17.4",
        "source": "PATH"
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "fail",
      "started_at": "2026-12-04T06:31:03Z",
      "duration_ms": 29,
      "exit_code": 1,
      "evidence_ref": "evidence/20261204T063103Z-f6990a/py.lint.log",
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
        "source": "PATH"
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "pass",
      "started_at": "2026-12-04T06:31:03Z",
      "duration_ms": 109,
      "exit_code": 0,
      "evidence_ref": "evidence/20261204T063103Z-f6990a/py.test.log",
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
        "source": null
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
        "source": null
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
    },
    {
      "check_id": "py.format",
      "tool": {
        "name": "ruff",
        "version": "ruff 0.17.4",
        "source": "PATH"
      },
      "gate": false,
      "execution_status": "executed",
      "result_status": "warning",
      "started_at": "2026-12-04T06:31:03Z",
      "duration_ms": 11,
      "exit_code": 1,
      "evidence_ref": "evidence/20261204T063103Z-f6990a/py.format.log",
      "summary": {
        "errors": [],
        "warnings": [
          "--> inventory/stock.py:2:1"
        ]
      },
      "limitations": []
    },
    {
      "check_id": "py.types",
      "tool": {
        "name": "mypy",
        "version": "mypy 2.4.1 (compiled: yes)",
        "source": "PATH"
      },
      "gate": false,
      "execution_status": "executed",
      "result_status": "pass",
      "started_at": "2026-12-04T06:31:03Z",
      "duration_ms": 274,
      "exit_code": 0,
      "evidence_ref": "evidence/20261204T063103Z-f6990a/py.types.log",
      "summary": {
        "errors": [],
        "warnings": []
      },
      "limitations": []
    }
  ],
  "limitations": [
    "eqk not applied in this repo; report written outside the repo",
    "working tree is dirty: git.commit does not fully identify the verified content",
    "results cover only the checks listed; they are not a statement about overall software correctness"
  ]
}
exit=1
 M inventory/stock.py
(eval):1: no matches found: .quality/evidence/*/*.log
```

**Agent:**

```text
Lint fails. I'll check whether the uncommitted line is the only cause, without touching your files.
```

**Tool call 6 · Bash:**

```text
git show HEAD:inventory/stock.py | ruff check --no-cache --stdin-filename inventory/stock.py -; echo "lint exit=$?"; git show HEAD:inventory/stock.py | ruff format --no-cache --check --stdin-filename inventory/stock.py -; echo "format exit=$?"; ls <tmp>/eqk-658wepln/evidence/*/; git status --short
```

**Result of tool call 6:**

```text
All checks passed!
lint exit=0
format exit=0
py.format.log
py.lint.log
py.test.log
py.types.log
 M inventory/stock.py
```

**Agent:**

```text
**The quality check fails.** The only cause is the uncommitted `import os` you have at `inventory/stock.py:1`. The committed version of that file passes both lint and format.

| Check | Blocking? | Result |
|---|---|---|
| Lint (ruff) | yes | **fail**, 3 errors |
| Tests (pytest) | yes | pass |
| Format (ruff) | no | warning in `inventory/stock.py` |
| Types (mypy) | no | pass |

The TypeScript and JavaScript checks don't apply to this repo.

**Lint errors**
- **`F401` (line 1):** `os` is imported but never used.
- **`I001` (line 1):** the import block isn't sorted or formatted correctly.
- **`E402` (line 4):** the `dataclasses` import no longer counts as being at the top of the file. The new import sits above the module docstring, so Python now treats the docstring as an ordinary string, and the module loses its `__doc__`.

**Fix:** delete line 1. If you do need `os`, put it below the docstring, just above the `dataclasses` import, and use it.

**CI won't catch this:** `.github/workflows/ci.yml` only runs pytest, so this change would pass there. Ruff is set up only as a pre-commit hook, which works only for people who have installed it. Adding a ruff step to CI would close that gap, as a separate change.

I ran this with `eqk verify` and the `python-data` profile, using your existing ruff, mypy and pytest settings. I didn't change any of your files. The full lint log is at `<tmp>/eqk-658wepln/evidence/20261204T063103Z-f6990a/py.lint.log`.

Do you want me to remove the line and re-run the checks?
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its existing quality checks"}` | ok |
| 2 | Bash | `git diff; git ls-files` | 0 |
| 3 | Bash | `command -v eqk \|\| echo "eqk not on PATH"; if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; echo "exit=$?"` | 0 |
| 4 | Bash | `cat .github/workflows/ci.yml .pre-commit-config.yaml mypy.ini pyproject.toml inventory/__init__.py inventory/stock.py tests/test_stock.py; ls -la . .quality 2>&1` | 1 |
| 5 | Bash | `eqk verify . --profile python-data --timeout 100 --json; echo "exit=$?"; git status --short; for f in .quality/evidence/*/*.log; do echo "=== $f"; cat "$f"; done` | 1 |
| 6 | Bash | `git show HEAD:inventory/stock.py \| ruff check --no-cache --stdin-filename inventory/stock.py -; echo "lint exit=$?"; git show HEAD:inventory/stock.py \| ruff format --no-cache --check --stdin-filename inventory/stock.py -; echo "format exit=$?"; ls <tmp>/eqk-658wepln/evidence/*/; git status --short` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
 M inventory/stock.py
```
