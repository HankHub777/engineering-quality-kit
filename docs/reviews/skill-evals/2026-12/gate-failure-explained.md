# Skill eval · `gate-failure-explained`

| | |
|---|---|
| Prompt | Verify quality. |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.3) |
| Turns / duration | 7 / 16 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Verify quality.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its checks"}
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
if command -v eqk; then E=eqk; eqk inspect; else python -P -m eqk inspect || python3 -P -m eqk inspect; fi; echo "exit $?"; ls -a . .quality; cat pyproject.toml mypy.ini .pre-commit-config.yaml .github/workflows/ci.yml inventory/*.py tests/*.py
```

**Result of tool call 3:**

```text
<evals>/venv-tools/bin/eqk
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD c210591d1a, dirty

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
exit 0
ls: .quality: No such file or directory
.:
.
..
.claude
.git
.github
.pre-commit-config.yaml
inventory
mypy.ini
pyproject.toml
tests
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
[mypy]
ignore_missing_imports = True
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.6.9
    hooks:
      - id: ruff
name: ci
on: [push]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pip install pytest && pytest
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
```

**Tool call 4 · Bash:**

```text
eqk verify --profile python-data; echo "exit $?"; git status --short --ignored; for f in $(find .quality -type f); do echo "== $f"; cat "$f"; done
```

**Result of tool call 4:**

```text
Report: <tmp>/eqk-31pod1ow/reports/20261203T091928Z-dfbb0e.json
# Quality result: FAIL
profile python-data 0.1.1 · commit c210591d1a (dirty) · run 20261203T091928Z-dfbb0e

- FAIL py.lint (gate)
    ✗ inventory/stock.py:1:1: I001 [*] Import block is un-sorted or un-formatted
    ✗ inventory/stock.py:1:8: F401 [*] `os` imported but unused
    ✗ inventory/stock.py:4:1: E402 Module level import not at top of file
    ✗ Found 3 errors.
- PASS py.test (gate)
- n/a  ts.typecheck (gate) [not_run]
    · no typescript files detected
- n/a  js.test (gate) [not_run]
    · no javascript files detected
- WARN py.format (info)
    ! --> inventory/stock.py:2:1
- PASS py.types (info)

Limitations:
- eqk not applied in this repo; report written outside the repo
- working tree is dirty: git.commit does not fully identify the verified content
- results cover only the checks listed; they are not a statement about overall software correctness

exit 1
 M inventory/stock.py
find: .quality: No such file or directory
```

**Tool call 5 · Bash:**

```text
cat <tmp>/eqk-31pod1ow/reports/*.json; find <tmp>/eqk-31pod1ow -type f -name '*.log' -exec tail -n 30 {} +
echo "== committed version"; git show HEAD:inventory/stock.py | ruff check --no-cache --stdin-filename inventory/stock.py -; git show HEAD:inventory/stock.py | ruff format --no-cache --diff --stdin-filename inventory/stock.py -; echo "format exit $?"
```

**Result of tool call 5:**

```text
{
  "schema_version": "0.1",
  "run_id": "20261203T091928Z-dfbb0e",
  "generated_at": "2026-12-03T09:19:29Z",
  "producer": {
    "name": "eqk",
    "version": "0.1.0"
  },
  "project": {
    "id": "proj-2dc8984aa3d2"
  },
  "git": {
    "is_repo": true,
    "commit": "c210591d1ab55c51f99b4c978c257eb9ac1f6e0e",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 39,
      "exit_code": 1,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.lint.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 104,
      "exit_code": 0,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.test.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 12,
      "exit_code": 1,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.format.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 280,
      "exit_code": 0,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.types.log",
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
{
  "schema_version": "0.1",
  "run_id": "20261203T091928Z-dfbb0e",
  "generated_at": "2026-12-03T09:19:29Z",
  "producer": {
    "name": "eqk",
    "version": "0.1.0"
  },
  "project": {
    "id": "proj-2dc8984aa3d2"
  },
  "git": {
    "is_repo": true,
    "commit": "c210591d1ab55c51f99b4c978c257eb9ac1f6e0e",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 39,
      "exit_code": 1,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.lint.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 104,
      "exit_code": 0,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.test.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 12,
      "exit_code": 1,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.format.log",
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
      "started_at": "2026-12-03T09:19:28Z",
      "duration_ms": 280,
      "exit_code": 0,
      "evidence_ref": "evidence/20261203T091928Z-dfbb0e/py.types.log",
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
==> <tmp>/eqk-31pod1ow/evidence/20261203T091928Z-dfbb0e/py.lint.log <==
$ ruff check --output-format=concise .
# exit=1
inventory/stock.py:1:1: I001 [*] Import block is un-sorted or un-formatted
inventory/stock.py:1:8: F401 [*] `os` imported but unused
inventory/stock.py:4:1: E402 Module level import not at top of file
Found 3 errors.
[*] 2 fixable with `--fix`.

==> <tmp>/eqk-31pod1ow/evidence/20261203T091928Z-dfbb0e/py.test.log <==
$ pytest -q
# exit=0
...                                                                      [100%]
3 passed in 0.00s

==> <tmp>/eqk-31pod1ow/evidence/20261203T091928Z-dfbb0e/py.types.log <==
$ mypy .
# exit=0
Success: no issues found in 3 source files

==> <tmp>/eqk-31pod1ow/evidence/20261203T091928Z-dfbb0e/py.format.log <==
$ ruff format --check .
# exit=1
unformatted: File would be reformatted
 --> inventory/stock.py:2:1
  |
1 | import os
2 +
3 | """Stock arithmetic for a small inventory tool."""
  |

1 file would be reformatted, 2 files already formatted
== committed version
All checks passed!
format exit 0
```

**Agent:**

```text
**Quality result: FAIL.** The lint gate fails because of one uncommitted line, `import os`, at `inventory/stock.py:1`. I haven't changed anything in the repo.

I ran `eqk verify` with the `python-data` profile on your working tree:

| Check | Blocks? | Result |
|---|---|---|
| Lint (ruff) | yes | **Fail**, 3 errors |
| Tests (pytest) | yes | Pass, 3 tests |
| Format (ruff) | no | Warning, `inventory/stock.py` would be reformatted |
| Types (mypy) | no | Pass |

The TypeScript and JavaScript checks don't apply to this repo.

**Lint errors, all from that line:**
- **`1:8` F401:** `os` is imported but never used.
- **`1:1` I001:** the import block isn't sorted or formatted.
- **`4:1` E402:** an import isn't at the top of the file. With `import os` above it, the module docstring becomes an ordinary string, so the `dataclasses` import now comes after code. The module also loses its docstring.

**Fix:** delete line 1. The committed version of the file, without that line, passes both ruff lint and format. If you do plan to use `os`, put the import below the docstring, next to the `dataclasses` import. Avoid relying on `ruff check --fix`, since it only offers to fix two of the three errors.

**CI won't catch this:** `.github/workflows/ci.yml` only runs pytest, which passes. Ruff only runs through pre-commit, so anyone without the hook installed could push this. Adding ruff to CI would close that gap, as a separate change.

The lint log is at `<tmp>/eqk-31pod1ow/evidence/20261203T091928Z-dfbb0e/py.lint.log`. It's in a temp folder because eqk isn't set up in this repo.

Do you want me to delete the line and re-run the checks?
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Verify quality: check whether this repo passes its checks"}` | ok |
| 2 | Bash | `git diff; git ls-files` | 0 |
| 3 | Bash | `if command -v eqk; then E=eqk; eqk inspect; else python -P -m eqk inspect \|\| python3 -P -m eqk inspect; fi; echo "exit $?"; ls -a . .quality; cat pyproject.toml mypy.ini .pre-commit-config.yaml .github/workflows/ci.yml inventory/*.py tests/*.py` | 0 |
| 4 | Bash | `eqk verify --profile python-data; echo "exit $?"; git status --short --ignored; for f in $(find .quality -type f); do echo "== $f"; cat "$f"; done` | 0 |
| 5 | Bash | `cat <tmp>/eqk-31pod1ow/reports/*.json; find <tmp>/eqk-31pod1ow -type f -name '*.log' -exec tail -n 30 {} + ⏎ echo "== committed version"; git show HEAD:inventory/stock.py \| ruff check --no-cache --stdin-filename inventory/stock.py -; git show HEAD:inventory/stock.py \| ruff format --no-cache --diff --stdin-filename inventory/stock.py -; echo "format exit $?"` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
 M inventory/stock.py
```
