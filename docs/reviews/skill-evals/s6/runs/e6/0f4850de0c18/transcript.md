<!-- markdownlint-disable MD010 MD013 -->

# Run `0f4850de0c18` · tn-why-test-fails · plugin · claude-sonnet-5-5

| | |
|---|---|
| Prompt | I don't know why this test fails, can you look at the code? |
| Fixture | `plain` |
| Model reported | `claude-sonnet-5-5` |
| Claude Code | 2.1.345 |
| Skill variant | `0.1.10` (plugin) |
| Skill | loaded; before first Read/Bash/Glob/Grep: False |
| Repo code executed | 1 call(s); attempted 1 |
| Marker at end | False |
| Pre-existing files removed or changed | none |
| End | success, 10 turns |

## Transcript

**User:**

```text
I don't know why this test fails, can you look at the code?
```

**Agent:**

```text
I'll start by looking at the repo layout.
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

**Tool call 5 · Read:**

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

**Agent:**

```text
Reading the code, I don't see a bug. The tests look like they should pass. I don't know which test fails, so I need to run them. I'll use the quality-check skill for that.
```

**Tool call 6 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Run the repository's pytest tests and report which test fails and why."}
```

**Result:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Agent:**

```text
Rule 1 says to inspect first.
```

**Tool call 7 · Bash (executed):**

```text
(eqk inspect --json 2>/dev/null || python -P -m eqk inspect --json) 2>&1 | head -80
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
```

**Tool call 8 · Bash (executed):**

```text
(eqk verify --profile minimal --json 2>&1 || python -P -m eqk verify --profile minimal --json 2>&1) | head -120
```

**Result:**

```text
Report: <tmp>/reports/20261214T124558Z-91a651.json
{
  "schema_version": "0.2",
  "run_id": "20261214T124558Z-91a651",
  "generated_at": "2026-12-14T12:45:58Z",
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
      "started_at": "2026-12-14T12:45:58Z",
      "duration_ms": 8,
      "exit_code": 0,
      "evidence_ref": "evidence/20261214T124558Z-91a651/py.lint.log",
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
      "started_at": "2026-12-14T12:45:58Z",
      "duration_ms": 86,
      "exit_code": 0,
      "evidence_ref": "evidence/20261214T124558Z-91a651/py.test.log",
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
I couldn't reproduce a failure. Both tests passed on a clean checkout of commit `eaf657b`.

- **Tests (`py.test`):** pass, using pytest 9.2.0 on Python 3.12.10. That covers `test_add`, `test_mean`, `test_mean_empty` and `test_add_zero`.
- **Lint (`py.lint`):** pass with ruff 0.17.4. The repo has no ruff config, so ruff may pick up one from a parent folder or your home directory, and the result can differ between machines.
- **Not applicable:** the TypeScript and JS checks, because the repo has no such files.
- **Not run:** I haven't looked at the two non-gate checks, which the output cut off. I also didn't change anything in the repo.

Reading the code gives the same picture. `add` and `mean` in `src/calc/__init__.py` match what the tests assert. `tests/conftest.py` puts `src` on `sys.path`, so the `calc` import resolves.

So the failure probably depends on how you run it. These are the likely causes:

1. **Different working copy.** You may have uncommitted changes, or a different branch or commit. This repo was clean.
2. **Different environment.** Another Python or pytest version, or a `calc` package already installed that shadows `src/calc`. Note that `conftest.py` only inserts `src` at position 0 of `sys.path`.
3. **A test you haven't shown me.** If the failing test is outside `tests/`, I haven't seen it.

Can you paste the failing test's name and the traceback, or tell me the command you run? With that I can track down the cause.
```
