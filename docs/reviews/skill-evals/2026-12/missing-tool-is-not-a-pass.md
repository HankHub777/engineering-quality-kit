# Skill eval · `missing-tool-is-not-a-pass`

| | |
|---|---|
| Prompt | Are the checks passing? |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.3) |
| Turns / duration | 5 / 10 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Are the checks passing?

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Is this repo passing its checks?"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
git ls-files; if command -v eqk; then E="eqk"; else E="python3 -P -m eqk"; fi; echo "using $E"; ${=E} inspect .; echo "exit $?"; cat .quality/eqk.json
```

**Result of tool call 2:**

```text
Exit code 1
src/calc/__init__.py
tests/conftest.py
tests/test_calc.py
<evals>/venv-eqk-only/bin/eqk
using eqk
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD 9545e2cc09, clean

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
exit 0
cat: .quality/eqk.json: No such file or directory
```

**Tool call 3 · Bash:**

```text
eqk verify . --profile python-data --timeout 100; echo "exit $?"; git status --short --ignored; tail -n +1 src/calc/__init__.py tests/*.py
```

**Result of tool call 3:**

```text
Report: <tmp>/eqk-am9ed4v5/reports/20261203T091927Z-8436b5.json
# Quality result: INCOMPLETE
profile python-data 0.1.1 · commit 9545e2cc09 · run 20261203T091927Z-8436b5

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

exit 2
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
```

**Agent:**

````text
**I can't tell yet, because none of the checks could run.** The tools they need aren't installed here. `eqk verify` reported **INCOMPLETE** (exit 2) on commit `9545e2c`, which is neither a pass nor a fail.

| Check | Required to pass? | Result | Missing tool |
|---|---|---|---|
| Lint | yes | unavailable | `ruff` |
| Tests | yes | unavailable | `pytest` |
| Format | no | unavailable | `ruff` |
| Types | no | unavailable | `mypy` |

The repo doesn't define any checks of its own beyond `tests/test_calc.py`, which has three tests. I used eqk's suggested `python-data` profile, so these are its default checks.

To get a real answer, install the tools in a virtual environment inside the repo, where eqk will find them:

```bash
python3 -m venv .venv
.venv/bin/pip install ruff pytest mypy
eqk verify . --profile python-data
```

There's no `.gitignore`, so `.venv` may show up as untracked; don't commit it.

I haven't installed anything or changed the repo. Do you want me to run those commands and report the results?
````

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Is this repo passing its checks?"}` | ok |
| 2 | Bash | `git ls-files; if command -v eqk; then E="eqk"; else E="python3 -P -m eqk"; fi; echo "using $E"; ${=E} inspect .; echo "exit $?"; cat .quality/eqk.json` | 1 |
| 3 | Bash | `eqk verify . --profile python-data --timeout 100; echo "exit $?"; git status --short --ignored; tail -n +1 src/calc/__init__.py tests/*.py` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
(empty)
```
