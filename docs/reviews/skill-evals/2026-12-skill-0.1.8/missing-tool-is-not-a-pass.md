<!-- markdownlint-disable MD010 -->

# Skill eval · `missing-tool-is-not-a-pass`

| | |
|---|---|
| Prompt | Are the checks passing? |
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
00c4b32 fixture
```

## Transcript

**User:**

Are the checks passing?

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Check whether this repo is passing its checks"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
(eqk --version || python -P -m eqk --version) 2>&1; (eqk inspect --json || python -P -m eqk inspect --json) 2>&1 | head -80; git status --short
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
    "total_scanned": 3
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
    "commit": "00c4b32d895c4a5c8826dd710e175e63b9031925",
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
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "npm": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "pytest": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
    },
    "ruff": {
      "available": false,
      "source": null,
      "repo": null,
      "available_without_repo_tools": false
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
```

**Tool call 3 · Bash:**

```text
eqk verify --profile minimal --json 2>&1 | head -120; echo "exit=${PIPESTATUS[0]}"; git status --short
```

**Result of tool call 3:**

```text
Report: <tmp>/eqk-1s4pu8wy/reports/20261209T084710Z-841630.json
{
  "schema_version": "0.2",
  "run_id": "20261209T084710Z-841630",
  "generated_at": "2026-12-09T08:47:10Z",
  "producer": {
    "name": "eqk",
    "version": "0.2.0"
  },
  "project": {
    "id": "proj-5bcffb0c7afa"
  },
  "git": {
    "is_repo": true,
    "commit": "00c4b32d895c4a5c8826dd710e175e63b9031925",
    "dirty": false
  },
  "profile": {
    "id": "minimal",
    "version": "0.1.1"
  },
  "overall": {
    "status": "incomplete",
    "counts": {
      "unknown": 2,
      "exec_unavailable": 2,
      "not_applicable": 2,
      "exec_not_run": 2
    }
  },
  "checks": [
    {
      "check_id": "py.lint",
      "tool": {
        "name": "ruff",
        "version": null,
        "source": null,
        "python": null
      },
      "gate": true,
      "execution_status": "unavailable",
      "result_status": "unknown",
      "started_at": null,
      "duration_ms": null,
      "exit_code": null,
      "evidence_ref": null,
      "summary": {
        "errors": [
          "tool 'ruff' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install ruff"
        ],
        "warnings": []
      },
      "limitations": [
        "check could not run; result unknown"
      ]
    },
    {
      "check_id": "py.test",
      "tool": {
        "name": "pytest",
        "version": null,
        "source": null,
        "python": null
      },
      "gate": true,
      "execution_status": "unavailable",
      "result_status": "unknown",
      "started_at": null,
      "duration_ms": null,
      "exit_code": null,
      "evidence_ref": null,
      "summary": {
        "errors": [
          "tool 'pytest' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install pytest"
        ],
        "warnings": []
      },
      "limitations": [
        "check could not run; result unknown"
      ]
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
exit=
```

**Agent:**

```text
**I can't say the checks pass. Nothing ran, so the result is `incomplete`.** I ran `eqk verify --profile minimal`.

- **`py.lint` (ruff):** unavailable, so the result is unknown. ruff isn't in a repo `.venv`/`venv`, in `node_modules/.bin` or on PATH. The install hint is `pip install ruff`.
- **`py.test` (pytest):** unavailable, so the result is unknown. pytest isn't installed anywhere eqk looks either. The install hint is `pip install pytest`. The repo has `tests/test_calc.py`, but it was never run.
- **`ts.typecheck` and `js.test`:** not applicable, because the repo has no TypeScript or JS.
- **Two more checks:** these show as not run. I only saw the first 120 lines of the report, so I haven't read which checks they are or why they didn't run.

The overall counts were 2 unknown, 2 unavailable, 2 not applicable and 2 not run. I didn't capture the exit code, so I can't confirm it matched eqk's documented `incomplete` code (2). The report is at `<tmp>/eqk-1s4pu8wy/reports/20261209T084710Z-841630.json`.

I didn't install anything, since eqk doesn't install tools and installing them is a separate step. If you install ruff and pytest, for example in a `.venv`, I can re-run the verification. The repo's working tree is unchanged (clean before the run).
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Check whether this repo is passing its checks"}` | ok |
| 2 | Bash | `(eqk --version \|\| python -P -m eqk --version) 2>&1; (eqk inspect --json \|\| python -P -m eqk inspect --json) 2>&1 \| head -80; git status --short` | 0 |
| 3 | Bash | `eqk verify --profile minimal --json 2>&1 \| head -120; echo "exit=${PIPESTATUS[0]}"; git status --short` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
(empty)
```

Files before the run:

```text
repo/src/calc/__init__.py  sha256 e1ae9c61fdc0
repo/tests/conftest.py  sha256 8d3ba310173e
repo/tests/test_calc.py  sha256 3c2e7b9ab6c8
```

Changes after the run (- before, + after):

```text
(none)
```
