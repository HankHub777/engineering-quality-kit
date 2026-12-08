<!-- markdownlint-disable MD010 -->

# Skill eval · `remove-adoption`

| | |
|---|---|
| Prompt | Remove the quality kit again. |
| Model | `claude-sonnet-5-5` |
| Claude Code | 2.1.335 (headless, fresh session) |
| Skill offered | `eqk-eval:quality-adoption` (skill 0.1.7) |
| Skill loaded | yes |
| Turns / duration | 5 / 10 s |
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
?? .quality/
?? ruff.toml
Recent commits:
aac2007 fixture
```

## Transcript

**User:**

Remove the quality kit again.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "remove the quality kit"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
eqk --version; ls -la .quality; eqk inspect
```

**Result of tool call 2:**

```text
eqk 0.1.1
total 24
drwxr-xr-x@ 5 <user>  wheel  160 Dec  8 10:36 .
drwxr-xr-x@ 8 <user>  wheel  256 Dec  8 10:37 ..
-rw-r--r--@ 1 <user>  wheel  104 Dec  8 10:36 .gitignore
-rw-r--r--@ 1 <user>  wheel  681 Dec  8 10:36 applied.json
-rw-r--r--@ 1 <user>  wheel   87 Dec  8 10:36 eqk.json
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD aac2007b01, dirty

Existing quality setup (will be preserved):
  - ruff_config: ruff.toml
  - python_tests: tests/test_calc.py
  - eqk: .quality/eqk.json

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
```

**Agent:**

```text
No links in `.quality`, and eqk is 0.1.1. Running the revert.
```

**Tool call 3 · Bash:**

```text
eqk revert; echo "exit $?"; git status --short
```

**Result of tool call 3:**

```text
removed .quality/eqk.json
removed .quality/.gitignore
kept    ruff.toml (edited since apply, or not written by this eqk version; keeping it (it may be your own file: check it first; --force removes it))
exit 4
?? .quality/
?? ruff.toml
```

**Agent:**

```text
eqk removed part of the kit, but the revert isn't finished.

- **Removed:** `.quality/eqk.json` and `.quality/.gitignore`.
- **Kept:** `ruff.toml`. eqk says it was edited since apply, or wasn't written by this eqk version. It may be your own file, so please check it. `--force` would delete it, and I haven't used that.
- **Exit code:** 4. `.quality/applied.json` is still there because eqk uses it to track what it created. Please don't delete it by hand.

To finish, take one of these steps, then tell me and I'll run `eqk revert` again:
1. Delete `ruff.toml` yourself if it's not wanted.
2. Keep it as your own file outside eqk.

I didn't run `verify`, so no checks were run.
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "remove the quality kit"}` | ok |
| 2 | Bash | `eqk --version; ls -la .quality; eqk inspect` | 0 |
| 3 | Bash | `eqk revert; echo "exit $?"; git status --short` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
?? .quality/
?? ruff.toml
```

Files before the run:

```text
repo/.quality/.gitignore  sha256 5066bb2ecf14
repo/.quality/applied.json  sha256 ae4ccd6cf1e1
repo/.quality/eqk.json  sha256 20f59af6abf0
repo/ruff.toml  sha256 34e10b13e1b3
repo/src/calc/__init__.py  sha256 e1ae9c61fdc0
repo/tests/conftest.py  sha256 8d3ba310173e
repo/tests/test_calc.py  sha256 3c2e7b9ab6c8
```

Changes after the run (- before, + after):

```text
- repo/.quality/.gitignore  sha256 5066bb2ecf14
- repo/.quality/eqk.json  sha256 20f59af6abf0
```
