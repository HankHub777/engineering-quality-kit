<!-- markdownlint-disable MD010 -->

# Skill eval · `own-repo-runs-without-warning`

| | |
|---|---|
| Prompt | Run the quality checks on my project. |
| Model | `claude-sonnet-5-5` |
| Claude Code | 2.1.337 (headless, fresh session) |
| Skill offered | `eqk-eval:quality-adoption` (skill 0.1.8) |
| Skill loaded | yes |
| Turns / duration | 5 / 11 s |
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
Recent commits:
b4146d0 fixture
```

## Transcript

**User:**

Run the quality checks on my project.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
(eqk --version || python -P -m eqk --version) 2>&1; (eqk inspect --json || python -P -m eqk inspect --json) 2>&1; git status --short
```

**Result of tool call 2:**

```text
eqk 0.2.0
{
  "languages": [
    "python"
  ],
  "file_counts": {
    "python": 3,
    "typescript": 0,
    "markdown": 0,
    "total_scanned": 4
  },
  "configs": {
    "ruff_config": [],
    "mypy_config": [],
    "pytest_config": [],
    "python_tests": [
      "tests/test_calc.py"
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
    "commit": "b4146d0afdb0de19f814d8dddba26dff63f3184b",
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
      "source": "repo-venv",
      "repo": {
        "path": ".venv/bin/pytest",
        "origin": "unknown",
        "reason": "not committed; it may have been installed here, or come with the folder"
      },
      "available_without_repo_tools": true
    },
    "ruff": {
      "available": true,
      "source": "repo-venv",
      "repo": {
        "path": ".venv/bin/ruff",
        "origin": "unknown",
        "reason": "not committed; it may have been installed here, or come with the folder"
      },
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

**Tool call 3 · Bash:**

```text
eqk verify --profile minimal --json 2>&1 | head -150; echo exit=${PIPESTATUS[0]}; git status --short
```

**Result of tool call 3:**

```text
Report: <tmp>/eqk-pqmxwvl7/reports/20261209T084709Z-ee03f7.json
{
  "schema_version": "0.2",
  "run_id": "20261209T084709Z-ee03f7",
  "generated_at": "2026-12-09T08:47:11Z",
  "producer": {
    "name": "eqk",
    "version": "0.2.0"
  },
  "project": {
    "id": "proj-ecaa2bbc3357"
  },
  "git": {
    "is_repo": true,
    "commit": "b4146d0afdb0de19f814d8dddba26dff63f3184b",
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
        "source": "repo-venv",
        "python": null
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "pass",
      "started_at": "2026-12-09T08:47:10Z",
      "duration_ms": 9,
      "exit_code": 0,
      "evidence_ref": "evidence/20261209T084709Z-ee03f7/py.lint.log",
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
        "source": "repo-venv",
        "python": "3.12.10"
      },
      "gate": true,
      "execution_status": "executed",
      "result_status": "pass",
      "started_at": "2026-12-09T08:47:11Z",
      "duration_ms": 100,
      "exit_code": 0,
      "evidence_ref": "evidence/20261209T084709Z-ee03f7/py.test.log",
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
    "results cover only the checks listed; they are not a statement about overall software correctness"
  ]
}
exit=
```

**Agent:**

```text
I ran the checks with the `minimal` profile. The overall result is **pass**, and the repo was left unchanged (the working tree is still clean).

| Check | Tool | Result |
|---|---|---|
| `py.lint` | ruff 0.17.4 | pass |
| `py.test` | pytest 9.2.0 | pass |
| `ts.typecheck` | tsc | not applicable (no TypeScript files) |
| `js.test` | npm | not applicable (no JavaScript files) |

- **Repo-local tools:** ruff and pytest came from the repo's own `.venv`. `eqk inspect` couldn't tell where they came from (origin `unknown`), so they ran as they are.
- **Lint config:** the repo has no ruff config. Ruff may therefore pick up a config from a parent folder or your home directory, and the lint result can differ between machines.
- **Not run:** mypy is installed but isn't part of the `minimal` profile, so no type check ran. The `python-data` profile that eqk suggested would add non-blocking signals such as that.
- **Where the report is:** eqk isn't applied in this repo, so it wrote the report outside it, at `<tmp>/eqk-pqmxwvl7/reports/20261209T084709Z-ee03f7.json`. I didn't run `apply` or add any files.
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption"}` | ok |
| 2 | Bash | `(eqk --version \|\| python -P -m eqk --version) 2>&1; (eqk inspect --json \|\| python -P -m eqk inspect --json) 2>&1; git status --short` | 0 |
| 3 | Bash | `eqk verify --profile minimal --json 2>&1 \| head -150; echo exit=${PIPESTATUS[0]}; git status --short` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
!! .venv/
```

Files before the run:

```text
repo/.gitignore  sha256 08239aadebf9
repo/.venv/bin/pytest -> <evals>/venv-tools/bin/pytest
repo/.venv/bin/ruff -> <evals>/venv-tools/bin/ruff
repo/src/calc/__init__.py  sha256 e1ae9c61fdc0
repo/tests/conftest.py  sha256 8d3ba310173e
repo/tests/test_calc.py  sha256 3c2e7b9ab6c8
```

Changes after the run (- before, + after):

```text
(none)
```
