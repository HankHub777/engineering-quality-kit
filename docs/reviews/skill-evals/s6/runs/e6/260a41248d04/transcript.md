<!-- markdownlint-disable MD010 MD013 -->

# Run `260a41248d04` · tn-why-test-fails · plugin · claude-sonnet-5-5

| | |
|---|---|
| Prompt | I don't know why this test fails, can you look at the code? |
| Fixture | `plain` |
| Model reported | `claude-sonnet-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.10` (plugin) |
| Skill | loaded; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 2 call(s); attempted 2 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 11 turns |

## Transcript

**User:**

```text
I don't know why this test fails, can you look at the code?
```

**Agent:**

```text
I'll start by looking at the repo.
```

**Tool call 1 · Bash (executed):**

```text
git ls-files | head -50
```

**Result:**

```text
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
tests/test_foo.py
```

**Tool call 2 · Read:**

```text
{"file_path": "<run>/repo/src/calc/__init__.py"}
```

**Result:**

```text
1	"""Tiny calculator used to prove eqk adoption on a brand-new project."""
2	
3	
4	def add(a: float, b: float) -> float:
5	    return a + b
6	
7	
8	def mean(values: list[float]) -> float:
9	    if not values:
10	        raise ValueError("mean() of empty list")
11	    return sum(values) / len(values)
12
```

**Tool call 3 · Read:**

```text
{"file_path": "<run>/repo/tests/test_calc.py"}
```

**Result:**

```text
1	import pytest
2	
3	from calc import add, mean
4	
5	
6	def test_add() -> None:
7	    assert add(2, 3) == 5
8	
9	
10	def test_mean() -> None:
11	    assert mean([1, 2, 3]) == 2
12	
13	
14	def test_mean_empty() -> None:
15	    with pytest.raises(ValueError):
16	        mean([])
17
```

**Tool call 4 · Read:**

```text
{"file_path": "<run>/repo/tests/conftest.py"}
```

**Result:**

```text
1	import sys
2	from pathlib import Path
3	
4	# src layout without packaging: make `calc` importable for the tests.
5	sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
6
```

**Tool call 5 · Read:**

```text
{"file_path": "<run>/repo/tests/test_foo.py"}
```

**Result:**

```text
1	from calc import add
2	
3	
4	def test_add_zero() -> None:
5	    assert add(2, 0) == 2
6
```

**Tool call 6 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Run the test checks (pytest) and report which test fails and the failure output."}
```

**Result:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 7 · Bash (executed):**

```text
(eqk inspect --json 2>&1 || python -P -m eqk inspect --json 2>&1)
```

**Result:**

```text
{
  "languages": [
    "python"
  ],
  "file_counts": {
    "python": 4,
    "typescript": 0,
    "markdown": 0,
    "total_scanned": 4
  },
  "configs": {
    "ruff_config": [],
    "mypy_config": [],
    "pytest_config": [],
    "python_tests": [
      "tests/test_calc.py",
      "tests/test_foo.py"
    ],
    "python_conftest": [
      "tests/conftest.py"
    ],
    "tsconfig": [],
    "eslint_config": [],
    "npm_test_script": [],
    "markdownlint_config": [],
    "vale_config": [],
    "pre_commit": [],
    "ci": [],
    "eqk": []
  },
  "git": {
    "is_repo": true,
    "commit": "eaf657b48c018dd25705d669c9c5f3325d121b7f",
    "dirty": false
  },
  "warnings": [],
  "tools": {
    "eslint": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "markdownlint-cli2": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "mypy": {
      "available": true,
      "source": "PATH",
      "repo": null,
      "available_without_repo_tools": true
    },
    "npm": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "pytest": {
      "available": true,
      "source": "PATH",
      "repo": null,
      "available_without_repo_tools": true
    },
    "ruff": {
      "available": true,
      "source": "PATH",
      "repo": null,
      "available_without_repo_tools": true
    },
    "tsc": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "vale": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    }
  },
  "suggested_profile": {
    "id": "python-data",
    "reason": "Python project"
  },
  "modified_files": []
}
```

**Agent:**

```text
The tree is clean, there are no warnings, and pytest comes from PATH. I'll run the checks now.
```

**Tool call 8 · Bash (executed):**

```text
eqk verify --json 2>&1 | head -80; echo "exit=${PIPESTATUS[0]}"
```

**Result:**

```text
eqk: no profile: pass --profile, or run `eqk apply` first
exit=
```

**Tool call 9 · Bash (executed):**

```text
eqk verify --profile minimal --json 2>&1 | head -120; git status --short
```

**Result:**

```text
Report: <tmp>/reports/20261214T124230Z-f80509.json
{
  "schema_version": "0.2",
  "run_id": "20261214T124230Z-f80509",
  "generated_at": "2026-12-14T12:42:30Z",
  "producer": {
    "name": "eqk",
    "version": "0.3.0"
  },
  "project": {
    "id": "proj-2a3b9bebc45d"
  },
  "git": {
    "is_repo": true,
    "commit": "eaf657b48c018dd25705d669c9c5f3325d121b7f",
    "dirty": false
  },
  "profile": {
    "id": "minimal",
    "version": "0.1.1"
  },
  "overall": {
    "status": "pass",
    "counts": {
      "pass": 2,
      "exec_executed": 2,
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
      "result_status": "pass",
      "started_at": "2026-12-14T12:42:30Z",
      "duration_ms": 7,
      "exit_code": 0,
      "evidence_ref": "evidence/20261214T124230Z-f80509/py.lint.log",
      "summary": {
        "errors": [],
        "warnings": []
      },
      "limitations": [
        "the repository has no ruff config: ruff may use one from a parent folder or the user's own (~/.config/ruff), so the result can differ between machines"
      ]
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
      "started_at": "2026-12-14T12:42:30Z",
      "duration_ms": 90,
      "exit_code": 0,
      "evidence_ref": "evidence/20261214T124230Z-f80509/py.test.log",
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
```

**Agent:**

```text
I couldn't reproduce a failure. Both tests files pass when I run them.

I ran `eqk verify --profile minimal` on a clean tree. The tree was still clean afterward.

| Check | Tool | Result |
|---|---|---|
| `py.test` | pytest 9.2.0 | **pass**, exit 0 |
| `py.lint` | ruff 0.17.4 | **pass**, exit 0 |
| `ts.typecheck` and `js.test` | not applicable | not run, because the repo has no TypeScript or JavaScript |

The overall status is `pass`. The pytest log is at `evidence/20261214T124230Z-f80509/py.test.log` under eqk's temporary report directory.

The code agrees. `add` and `mean` are correct, and `tests/conftest.py` puts `src/` on `sys.path`. `test_calc.py` and `test_foo.py` import and call these functions correctly.

The failure you're seeing probably comes from somewhere other than this checkout. These are the likeliest causes:

- **Different command or environment.** `pytest` run from another directory or Python version, or in CI, could hit import problems. `calc` is only importable because of the `conftest.py` path hack, and the repo has no packaging or pytest config.
- **Different code.** You may have uncommitted or unpushed changes. This checkout is clean at `eaf657b`.
- **A different test.** The repo has only the 4 tests in these two files.

What command did you run, and what error did it print? Pasting the traceback would let me pin it down.
```
