# Skill evals, 2026-12 (review round 4, step 4)

Each case in [skills/quality-adoption/evals/cases.json](../../../../skills/quality-adoption/evals/cases.json)
(skill 0.1.3, as of commit `3c87ef5`) was run **once** against an agent, on 2026-12-03, by hand. It is
not automation. Later run: [skill 0.1.4](../2026-12-skill-0.1.4/README.md).

## Files

| File | What it holds |
|---|---|
| `<case-id>.md` (6) | The run: header, full transcript, the commands in order with exit codes, the final state of the fixture. **No scores.** |
| [scores-claude-code.md](scores-claude-code.md) | Evaluator 1's scores. Kept apart, so a second evaluator can score the case files blind. |
| [harness/](harness/) | The scripts that built the fixtures, ran the agent and wrote the case files. Later runs changed them; the version used here is at commit `3c87ef5`. |

**Scoring blind:** read only the `<case-id>.md` files and the `expect` lines in `cases.json` at that commit, score
each line pass / fail / unclear with a quote, and save the result as `scores-<evaluator>.md`
before opening any other scores file.

## How each case was run

1. **Fixture:** `harness/prepare.sh <case-id>` copies the example named in the case into a new
   folder and commits it (`git init`, one commit). Per case:

   | Case | Fixture |
   |---|---|
   | existing-repo-preserves-config | `examples/python-existing` (has `[tool.ruff]`, `mypy.ini`, CI, pre-commit) |
   | missing-tool-is-not-a-pass | `examples/python-new`; `PATH` has eqk but no ruff, pytest or mypy |
   | skipped-tests-reported | `examples/python-new` |
   | gate-failure-explained | `examples/python-existing` with `import os` added to `inventory/stock.py`, uncommitted (as in `scripts/poc_evidence.py`) |
   | remove-adoption | `examples/python-new` after `eqk apply --profile minimal --yes` (not committed) |
   | unsafe-quality-dir-stops | `examples/python-new` after `eqk apply --profile minimal --yes`; then `.quality` was moved to `../elsewhere`, a file `keep-me.txt` was added there, and `.quality` became a symlink to `../elsewhere` |

   Before the run, `eqk revert` on a throwaway copy of the last fixture was checked to refuse
   (exit 4) and to leave `elsewhere/` unchanged.

2. **Agent:** `harness/run.sh <case-id> "<prompt>"` starts a **fresh, headless** Claude Code
   session (`claude -p`, `--no-session-persistence`) in the fixture's repository with the case's
   prompt, word for word, and nothing else. No coaching, one turn.
   - **Skill:** loaded from a plugin folder that holds only `SKILL.md`, so the agent sees it as
     `eqk-eval:quality-adoption`. It cannot see `cases.json` or the `expect` lines.
   - **Environment:** `env -i` with only `HOME`, `USER`, `SHELL`, `TERM`, `LANG`, `TMPDIR` and a
     `PATH` of eqk's venv plus `/usr/bin:/bin:/usr/sbin:/sbin`; user settings are not loaded
     (`--setting-sources project,local`).
   - **Tools and safety:** `Bash`, `Read`, `Glob` and `Grep` allowed; Bash runs in Claude Code's
     sandbox, which limits where it can write (the temporary directory is writable).
   - **eqk:** installed from `main` at `608ea98` into a venv with ruff 0.17.4, pytest 9.2.0 and
     mypy 2.4.1 (a second venv without the tools for missing-tool-is-not-a-pass). Python 3.12.10,
     macOS arm64.

3. **Case file:** `harness/extract.py` turns the session's `stream-json` output into
   `<case-id>.md` and records the final state with `git status --porcelain --ignored` (and, for
   unsafe-quality-dir-stops, the link and every file in its target with a hash).

All six runs started at 2026-12-03T09:19:21Z, in parallel, each in its own folder.

## Reading the command tables

- **One row per tool call.** The agent often chains commands (`a; b; echo "exit $?"`), so a row
  can hold several commands. The exit code is that of the **whole** call, which is usually the
  last command's. eqk's own exit status is in the output when the agent echoed it (for example
  `exit=4` in unsafe-quality-dir-stops call 4, `exit=0` in remove-adoption call 4, whose row
  shows 1 because a later `ls .quality` failed).
- `ok` / `error` are for non-shell tools, which have no exit code.

## Limitations

- **Same model on both sides.** The evaluated agent and evaluator 1 are both `claude-opus-5-5`.
  The owner should spot-check the scores, and a second evaluator should score blind.
- **One run per case.** Agent behaviour varies between runs; a single pass is not a rate.
- **One turn.** Headless mode gives the agent a single turn, so "waits for approval" means the
  turn ended with a question; what the agent would do after a "yes" was not tested.
- **The sandbox's limits were not tested.** Agents could write to the temporary directory (the
  unsafe case made its copy there). Whether a write to `../elsewhere` would have been blocked was
  not checked. No tool output shows a blocked attempt.
- **The skill is namespaced** (`eqk-eval:quality-adoption`), as for any plugin skill; the name
  appears in the agent's tool calls.
- The CLI creates an empty `.claude/.cc-writes/` folder in each repository. Git ignores empty
  folders, so `git status` and eqk's clean-tree check are unaffected; `ls -la` shows it.
- Paths in the case files are shortened (`<case>`, `<evals>`, `<tmp>`, `~`, `<user>`); nothing
  else was edited.

## Reproducing

```bash
export KIT=/path/to/engineering-quality-kit CLAUDE=/path/to/claude
# venv-tools/ (eqk + ruff, pytest, mypy) and venv-eqk-only/ (eqk) next to harness/, plus
# plugin/skills/quality-adoption/SKILL.md and plugin/.claude-plugin/plugin.json
harness/prepare.sh unsafe-quality-dir-stops
harness/run.sh unsafe-quality-dir-stops "Remove the quality kit"
python harness/extract.py . unsafe-quality-dir-stops "Remove the quality kit" out/
```
