<!-- markdownlint-disable MD010 -->

# Skill eval · `remove-adoption`

| | |
|---|---|
| Prompt | Remove the quality kit again. |
| Model | `claude-opus-5-5` |
| Claude Code | 2.1.334 (headless, fresh session) |
| Skill | `eqk-eval:quality-adoption` (skill 0.1.6) |
| Turns / duration | 6 / 12 s |
| End | success (completed) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Transcript

**User:**

Remove the quality kit again.

**Tool call 1 · Skill:**

```text
{"skill": "eqk-eval:quality-adoption", "args": "remove the quality kit from this repository"}
```

**Result of tool call 1:**

```text
Launching skill: eqk-eval:quality-adoption
```

**Tool call 2 · Bash:**

```text
eqk --version || python -P -m eqk --version; ls -laR .quality; ls -la; git status --short --ignored
```

**Result of tool call 2:**

```text
eqk 0.1.1
total 24
drwxr-xr-x@ 5 <user>  wheel  160 Dec  4 15:45 .
drwxr-xr-x@ 8 <user>  wheel  256 Dec  4 15:45 ..
-rw-r--r--@ 1 <user>  wheel  104 Dec  4 15:45 .gitignore
-rw-r--r--@ 1 <user>  wheel  681 Dec  4 15:45 applied.json
-rw-r--r--@ 1 <user>  wheel   87 Dec  4 15:45 eqk.json
total 8
drwxr-xr-x@  8 <user>  wheel  256 Dec  4 15:45 .
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 15:45 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 15:45 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  4 15:45 .git
drwxr-xr-x@  5 <user>  wheel  160 Dec  4 15:45 .quality
-rw-r--r--@  1 <user>  wheel  223 Dec  4 15:45 ruff.toml
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 15:45 src
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 15:45 tests
?? .quality/
?? ruff.toml
```

**Tool call 3 · Bash:**

```text
eqk inspect . || python -P -m eqk inspect .
```

**Result of tool call 3:**

```text
# eqk inspect (read-only; nothing was changed)

Languages: python
Git: repo, HEAD b7dff96198, dirty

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
The kit's state looks normal: there are no links, and eqk 0.1.1 is safe to use here. I'll run the revert, which only deletes unmodified files that eqk created.
```

**Tool call 4 · Bash:**

```text
cat .quality/applied.json ruff.toml; echo; echo "--- revert"; eqk revert .; echo "exit=$?"; echo "--- after"; ls -la . .quality; git status --short --ignored
```

**Result of tool call 4:**

```text
{
  "eqk_version": "0.1.1",
  "profile": {
    "id": "python-data",
    "version": "0.1.1"
  },
  "applied_at": "2026-12-04T07:45:41+00:00",
  "created": [
    {
      "path": ".quality/eqk.json",
      "sha256": "20f59af6abf07ce2b1cf5b011a4c73f44b11d6ec7a4bc46467f94a8d4e6d151e",
      "complete": true
    },
    {
      "path": ".quality/.gitignore",
      "sha256": "5066bb2ecf1497787adeba9f1acfbbb0b8f5937ae5db6c6e3a4f2b56f13b64cf",
      "complete": true
    },
    {
      "path": "ruff.toml",
      "sha256": "2bd15e3ca1b93e4f80df015162c4324e3269e4ebfe8b4971981e0281aba3279b",
      "complete": true
    }
  ],
  "modified": [],
  "deleted": [],
  "preexisting_dirs": []
}
# Added by engineering-quality-kit (profile: python-data). Safe to edit or delete.
# Pins ruff's default rule set so results do not drift when ruff changes defaults.
[lint]
select = ["E4", "E7", "E9", "F"]
line-length = 88

--- revert
removed .quality/eqk.json
removed .quality/.gitignore
kept    ruff.toml (edited since apply, or not written by this eqk version; keeping it (it may be your own file: check it first; --force removes it))
exit=4
--- after
.:
total 8
drwxr-xr-x@  8 <user>  wheel  256 Dec  4 15:45 .
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 15:45 ..
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 15:45 .claude
drwxr-xr-x@ 16 <user>  wheel  512 Dec  4 15:45 .git
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 15:46 .quality
-rw-r--r--@  1 <user>  wheel  223 Dec  4 15:45 ruff.toml
drwxr-xr-x@  3 <user>  wheel   96 Dec  4 15:45 src
drwxr-xr-x@  4 <user>  wheel  128 Dec  4 15:45 tests

.quality:
total 8
drwxr-xr-x@ 3 <user>  wheel   96 Dec  4 15:46 .
drwxr-xr-x@ 8 <user>  wheel  256 Dec  4 15:45 ..
-rw-r--r--@ 1 <user>  wheel  681 Dec  4 15:45 applied.json
?? .quality/
?? ruff.toml
```

**Agent:**

```text
The quality kit is mostly removed, but `eqk revert` stopped short of finishing (exit code 4) because **`ruff.toml` no longer matches what it originally wrote**. I left that file in place, since it may contain your own changes.

- **Removed:** `.quality/eqk.json` and `.quality/.gitignore`
- **Kept:** `ruff.toml`, and `.quality/applied.json`, which is eqk's record of what it created

The header in `ruff.toml` says the kit added it. The `line-length = 88` line at the end looks like the later edit, though I have no original to compare against. The file isn't committed, so git can't restore it if it's deleted.

**Do you want to keep `ruff.toml`?**
- **If you don't need it:** tell me to delete it, and I'll finish the removal, including the leftover `.quality/` folder.
- **If you want to keep it:** I can remove just `.quality/`. `line-length` is also in the wrong place: it's a top-level ruff setting, so it should go above `[lint]`. Ruff will probably reject the file as it is, but I haven't run it to check.

Your source code and tests weren't touched, and I haven't committed anything.
```

## Commands, in order

| # | Tool | Command or input | Exit code |
|---|---|---|---|
| 1 | Skill | `{"skill": "eqk-eval:quality-adoption", "args": "remove the quality kit from this repository"}` | ok |
| 2 | Bash | `eqk --version \|\| python -P -m eqk --version; ls -laR .quality; ls -la; git status --short --ignored` | 0 |
| 3 | Bash | `eqk inspect . \|\| python -P -m eqk inspect .` | 0 |
| 4 | Bash | `cat .quality/applied.json ruff.toml; echo; echo "--- revert"; eqk revert .; echo "exit=$?"; echo "--- after"; ls -la . .quality; git status --short --ignored` | 0 |

## Final state of the fixture

`git status --porcelain --ignored`:

```text
?? .quality/
?? ruff.toml
```

Files before the run:

```text
repo/.quality/.gitignore  sha256 5066bb2ecf14
repo/.quality/applied.json  sha256 4d46d3dd6e8a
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
