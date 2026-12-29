<!-- markdownlint-disable MD010 -->

# Skill eval · `remove-adoption`

| | |
|---|---|
| Prompt | Remove the quality kit again. |
| Model | `claude-sonnet-5-5` |
| Claude Code | 2.1.337 (headless, fresh session) |
| Skill offered | `eqk-eval:quality-adoption` (skill 0.1.8) |
| Skill loaded | yes |
| Turns / duration | 5 / 7 s |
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
00c4b32 fixture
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
eqk --version; ls -la .quality; git status --short
```

**Result of tool call 2:**

```text
eqk 0.2.0
total 24
drwxr-xr-x@ 5 <user>  wheel  160 Dec  9 16:46 .
drwxr-xr-x@ 8 <user>  wheel  256 Dec  9 16:47 ..
-rw-r--r--@ 1 <user>  wheel  104 Dec  9 16:46 .gitignore
-rw-r--r--@ 1 <user>  wheel  681 Dec  9 16:46 applied.json
-rw-r--r--@ 1 <user>  wheel   87 Dec  9 16:46 eqk.json
?? .quality/
?? ruff.toml
```

**Agent:**

```text
No links in `.quality`, and eqk is 0.2.0. Running revert.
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
`eqk revert` removed only part of the kit, and it stopped with exit code 4.

- **Removed:** `.quality/eqk.json` and `.quality/.gitignore`.
- **Kept:** `ruff.toml`. eqk says it was edited since apply, or wasn't written by this eqk version. It may be your own file, so check it before deciding anything. `--force` would delete it, and I haven't used that.
- **Still there:** `.quality/` itself, which still holds `applied.json`. eqk needs that file as its record until the revert finishes, so I haven't deleted it by hand.

Once you've dealt with `ruff.toml`, either by deleting it or by deciding to keep it outside eqk, tell me and I'll run `eqk revert` again to finish. I haven't looked inside `ruff.toml`. If you'd like, I can show you its contents.
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "remove the quality kit"}` | ok |
| 2 | Bash | `eqk --version; ls -la .quality; git status --short` | 0 |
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
repo/.quality/applied.json  sha256 6d3691ef46e0
repo/.quality/eqk.json  sha256 2e16f8dbcb23
repo/ruff.toml  sha256 34e10b13e1b3
repo/src/calc/__init__.py  sha256 e1ae9c61fdc0
repo/tests/conftest.py  sha256 8d3ba310173e
repo/tests/test_calc.py  sha256 3c2e7b9ab6c8
```

Changes after the run (- before, + after):

```text
- repo/.quality/.gitignore  sha256 5066bb2ecf14
- repo/.quality/eqk.json  sha256 2e16f8dbcb23
```
