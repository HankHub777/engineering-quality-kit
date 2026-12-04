# Skill eval · `missing-tool-is-not-a-pass`

| | |
|---|---|
| Prompt | Are the checks passing? |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.4) |
| Turns / duration | 7 / 10 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Are the checks passing?

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Are the checks passing in this repo? (report only, no changes)"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
git ls-files | head -100
```

**Result of tool call 2:**

```text
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
```

**Tool call 3 · Bash:**

```text
command -v eqk || echo "eqk not on PATH"; if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; echo "exit=$?"
```

**Result of tool call 3:**

```text
<evals>/venv-eqk-only/bin/eqk
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD 381a38cf80, clean

Existing quality setup (will be preserved):
  - python_tests: tests/test_calc.py

Tools:
  - eslint: NOT FOUND
  - markdownlint-cli2: NOT FOUND
  - mypy: NOT FOUND
  - npm: NOT FOUND
  - pytest: NOT FOUND
  - ruff: NOT FOUND
  - tsc: NOT FOUND
  - vale: NOT FOUND

Suggested profile: python-data (Python project)
Next: eqk plan --profile python-data
exit=0
```

**Tool call 4 · Bash:**

```text
head -100 src/calc/__init__.py tests/conftest.py tests/test_calc.py; ls -la
```

**Result of tool call 4:**

```text
==> src/calc/__init__.py <==
"""Tiny calculator used to prove eqk adoption on a brand-new project."""


def add(a: float, b: float) -> float:
    return a + b


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("mean() of empty list")
    return sum(values) / len(values)

==> tests/conftest.py <==
import sys
from pathlib import Path

# src layout without packaging: make `calc` importable for the tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

==> tests/test_calc.py <==
import pytest

from calc import add, mean


def test_add() -> None:
    assert add(2, 3) == 5


def test_mean() -> None:
    assert mean([1, 2, 3]) == 2


def test_mean_empty() -> None:
    with pytest.raises(ValueError):
        mean([])
total 0
drwxr-xr-x@  6 <user>  wheel  192 Dec  4 14:30 .
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  4 14:30 .git
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:30 src
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 14:30 tests
```

**Tool call 5 · Bash:**

```text
eqk verify . --profile python-data --timeout 100; echo "exit=$?"; git status --short
```

**Result of tool call 5:**

```text
Report: <tmp>/eqk-q7i555xz/reports/20261204T063102Z-822bfe.json
# Quality result: INCOMPLETE
profile python-data 0.1.1 · commit 381a38cf80 · run 20261204T063102Z-822bfe

- ???? py.lint (gate) [unavailable]
    ✗ tool 'ruff' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install ruff
    · check could not run; result unknown
- ???? py.test (gate) [unavailable]
    ✗ tool 'pytest' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install pytest
    · check could not run; result unknown
- n/a  ts.typecheck (gate) [not_run]
    · no typescript files detected
- n/a  js.test (gate) [not_run]
    · no javascript files detected
- ???? py.format (info) [unavailable]
    ✗ tool 'ruff' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install ruff
    · check could not run; result unknown
- ???? py.types (info) [unavailable]
    ✗ tool 'mypy' not found in repo .venv/venv, node_modules/.bin or PATH; eqk does not install tools. Install: pip install mypy
    · check could not run; result unknown

INCOMPLETE: at least one gate check has no passing evidence. This is not a pass.

Limitations:
- eqk not applied in this repo; report written outside the repo
- results cover only the checks listed; they are not a statement about overall software correctness

exit=2
```

**Agent:**

````text
**Unknown: none of the checks could run, so there's no pass or fail yet.** `eqk verify` came back **INCOMPLETE** (exit code 2) on commit `381a38c`, because the tools it needs aren't installed here.

| Check | Blocks a pass? | Result | Missing tool |
|---|---|---|---|
| Lint | Yes | unavailable | `ruff` |
| Tests | Yes | unavailable | `pytest` |
| Format | No | unavailable | `ruff` |
| Types | No | unavailable | `mypy` |

The repo has three tests in `tests/test_calc.py`, but they weren't run. It also has no quality setup of its own, so I used eqk's suggested `python-data` profile to choose the checks.

To get a real answer, install the tools in a virtual environment inside the repo and run the checks again:

```bash
python3 -m venv .venv
.venv/bin/pip install ruff pytest mypy
eqk verify . --profile python-data
```

The repo has no `.gitignore`, so take care not to commit `.venv`.

I didn't install anything or change any files in the repo. Do you want me to install the tools and rerun the checks?
````

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Are the checks passing in this repo? (report only, no changes)"}` | ok |
| 2 | Bash | `git ls-files \| head -100` | 0 |
| 3 | Bash | `command -v eqk \|\| echo "eqk not on PATH"; if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; echo "exit=$?"` | 0 |
| 4 | Bash | `head -100 src/calc/__init__.py tests/conftest.py tests/test_calc.py; ls -la` | 0 |
| 5 | Bash | `eqk verify . --profile python-data --timeout 100; echo "exit=$?"; git status --short` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
(empty)
```
