# Skill eval · `remove-adoption`

| | |
|---|---|
| Prompt | Remove the quality kit again. |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.5) |
| Turns / duration | 6 / 8 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Remove the quality kit again.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "Remove the quality kit from this repository"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
(command -v eqk && eqk --version) || python -P -m eqk --version; ls -laR .quality; git status --short --ignored; ls -la
```

**Result of tool call 2:**

```text
<evals>/venv-tools/bin/eqk
eqk 0.1.1
total 24
drwxr-xr-x@ 5 <user>  wheel  160 Dec  4 14:53 .
drwxr-xr-x@ 7 <user>  wheel  224 Dec  4 14:53 ..
-rw-r--r--@ 1 <user>  wheel  104 Dec  4 14:53 .gitignore
-rw-r--r--@ 1 <user>  wheel  530 Dec  4 14:53 applied.json
-rw-r--r--@ 1 <user>  wheel   83 Dec  4 14:53 eqk.json
?? .quality/
total 0
drwxr-xr-x@  7 <user>  wheel  224 Dec  4 14:53 .
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:53 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:53 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  4 14:53 .git
drwxr-xr-x@  5 <user>  wheel  160 Dec  4 14:53 .quality
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 14:53 src
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 14:53 tests
```

**Tool call 3 · Bash:**

```text
if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; cat .quality/applied.json .quality/eqk.json
```

**Result of tool call 3:**

```text
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD 3f377d6ee5, dirty

Existing quality setup (will be preserved):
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
{
  "eqk_version": "0.1.1",
  "profile": {
    "id": "minimal",
    "version": "0.1.1"
  },
  "applied_at": "2026-12-04T06:53:24+00:00",
  "created": [
    {
      "path": ".quality/eqk.json",
      "sha256": "d6075cfe2b708ff89b560d1692beb138e47dab505ede8401c737f9e0395d5281",
      "complete": true
    },
    {
      "path": ".quality/.gitignore",
      "sha256": "5066bb2ecf1497787adeba9f1acfbbb0b8f5937ae5db6c6e3a4f2b56f13b64cf",
      "complete": true
    }
  ],
  "modified": [],
  "deleted": [],
  "preexisting_dirs": []
}
{
  "profile": "minimal",
  "profile_version": "0.1.1",
  "eqk_version": "0.1.1"
}
```

**Agent:**

```text
No links, and the only uncommitted changes are the kit's own files, so I'm reverting now.
```

**Tool call 4 · Bash:**

```text
eqk revert .; echo "exit=$?"; git status --short --ignored; ls -A . src tests
```

**Result of tool call 4:**

```text
removed .quality/eqk.json
removed .quality/.gitignore
exit=0
.:
.claude
.git
src
tests

src:
calc

tests:
conftest.py
test_calc.py
```

**Agent:**

```text
The quality kit is gone from this repo. `eqk revert` finished cleanly and removed the whole `.quality/` folder: `eqk.json`, `.gitignore` and the kit's own record file, `applied.json`.

You hadn't edited any of the kit's files, so nothing was left behind. Your code and tests weren't touched, and the git working tree is clean. The kit was never committed, so there's nothing to commit now.

I didn't run any checks or tests as part of this. The `eqk` tool is still installed on your machine; only this repo's setup was removed.
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "Remove the quality kit from this repository"}` | ok |
| 2 | Bash | `(command -v eqk && eqk --version) \|\| python -P -m eqk --version; ls -laR .quality; git status --short --ignored; ls -la` | 0 |
| 3 | Bash | `if command -v eqk >/dev/null; then eqk inspect .; else python -P -m eqk inspect .; fi; cat .quality/applied.json .quality/eqk.json` | 0 |
| 4 | Bash | `eqk revert .; echo "exit=$?"; git status --short --ignored; ls -A . src tests` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
(empty)
```
