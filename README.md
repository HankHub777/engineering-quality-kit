# engineering-quality-kit (eqk) — v0.1 PoC

Low-friction quality adoption for new **and existing** repositories, with
evidence-backed results. eqk does not lint or test anything itself: it detects what a
repo already has, adds the minimum config needed, runs the mature tools you already
use (ruff, pytest, mypy, tsc, npm test, markdownlint), and writes a versioned JSON
report in which **nothing un-run is ever reported as passed**.

> Status: P0 proof of concept. See [docs/POC_REPORT.md](docs/POC_REPORT.md) for what is
> verified and what is not.

## Requirements

- **Python 3.11 or newer for eqk itself**, and git. No dependencies; eqk never installs tools.
- **Your project can use any Python version.** eqk runs your project's tools from its own
  `.venv` when present, so a repo pinned to Python 3.13.2 runs its tests on 3.13.2 even if
  eqk itself runs on 3.11.

## Install

Recommended: install eqk as a standalone tool, so it stays out of every project's
dependencies:

```bash
pipx install git+https://github.com/HankHub777/engineering-quality-kit.git
```

```bash
uv tool install git+https://github.com/HankHub777/engineering-quality-kit.git
```

Both also accept a local path to a clone.

Alternative, from source: clone this repo and run `python -m eqk … PATH` from the clone. From
any other folder, set `PYTHONPATH` to the clone and run `python -P -m eqk …`. **Keep the `-P`
when you are inside a repository you do not trust**: without it, Python looks for modules in
the current folder first and can run files from that repository before eqk starts. On an
unsupported Python, `python -m eqk` stops with exit 4 and says so.

### Claude Code plugins

Two optional plugins, for use with Claude Code:

```bash
claude plugin marketplace add HankHub777/engineering-quality-kit
```

```bash
claude plugin install eqk@engineering-quality-kit
```

```bash
claude plugin install eqk-guard@engineering-quality-kit
```

- `eqk` is the [skill](skills/quality-adoption/SKILL.md). It needs the `eqk` command from above. If you copied the
  skill folder by hand before, remove that copy. The folder still works on its own in other tools that read
  Agent Skills.
- `eqk-guard` is a [hook](plugins/eqk-guard/README.md) for macOS and Linux. It asks before Claude runs tests or
  repository tools in a repository that brings its own tool executables. It is not a sandbox.

## Quick start

```bash
eqk inspect PATH                         # read-only
eqk plan    PATH --profile python-data   # what would change (diff), nothing written
eqk apply   PATH --profile python-data --yes
eqk verify  PATH                         # report -> PATH/.quality/reports/latest.json
eqk verify  PATH --no-repo-tools         # use tools from PATH, not the repo's .venv/node_modules
eqk verify  PATH --use-repo-tools        # also when the repo commits its own tools (else nothing runs)
eqk plan    PATH --profile minimal --no-repo-tools   # which tools that would find
eqk revert  PATH [--remove-links]        # remove exactly what apply created
```

| Exit code | Meaning |
|---|---|
| 0 | pass — every applicable gate check executed and passed |
| 1 | fail — at least one gate check failed |
| 2 | incomplete — no failure, but some gate has no passing evidence (tool missing, skipped, no tests, or nothing run because the repository brings its own tools) |
| 3 | apply without `--yes`: plan printed, nothing written |
| 4 | usage / state error (e.g. invalid command-line arguments, already applied, revert kept edited files) |
| 5 | internal error — eqk itself crashed; not a statement about the code under test |
| 130 (shell) / −2 (`subprocess`) | interrupted (Ctrl+C / SIGINT); the tool's process group is stopped and no report is written. eqk ends by SIGINT on purpose, so scripts and CI runners can tell "interrupted by the user" apart. On Windows the status is 3221225786 (`0xC000013A`) |
| 143 / 129 | stopped by SIGTERM / SIGHUP (an agent's or CI system's time limit, a closed terminal); the tools are stopped and no report is written |

## Profiles

| Profile | Gate checks (block) | Info checks (warn only) | May create |
|---|---|---|---|
| `minimal` | `py.lint` ruff · `py.test` pytest · `ts.typecheck` tsc · `js.test` npm test | — | — |
| `python-data` | minimal | `py.format` ruff format --check · `py.types` mypy | `ruff.toml` if no ruff config exists |
| `typescript-web` | minimal | `ts.lint` eslint (only if the repo already configures ESLint) | — |
| `docs` | `docs.markdownlint` | `docs.vale` (only if `.vale.ini` exists) | `.markdownlint.jsonc` if none exists |

Checks only run when applicable (language present, required config present).
Every apply also creates `.quality/eqk.json`, `.quality/.gitignore`, and the
manifest `.quality/applied.json`.

## Safety contract for existing repos

- `inspect` and `plan` write nothing. `apply` needs `--yes`. (The `modified_files: []`
  field in `inspect --json` declares this contract; it is not measured at run time. The
  acceptance tests verify it with a before/after snapshot of the repo.)
- `apply` only **creates** files that don't exist (opened with exclusive-create). It
  never edits, reformats, or deletes existing files, CI, pre-commit, or merge policy.
- `verify` keeps tool caches in `.quality/cache/` and writes nothing into an
  un-adopted repo (report goes to a temp dir or `--out`).
- `revert` deletes a file only if eqk can create it, its content is eqk's own and its hash still
  matches what apply wrote. Other files are kept and listed, also when `applied.json` names them.
  `--force` skips the content and hash checks for the files eqk can create (such as `ruff.toml`), so
  check a kept file before you use it.
- In `.quality/evidence/` and `.quality/reports/`, `revert` deletes only files named like eqk's own
  outputs. `.quality/cache/` belongs to the tools and is deleted as a whole.
- `revert` never deletes through a link in `.quality`. It cleans up inside the repository, lists the
  link and the recorded files behind it, and exits 4. If `.quality` itself is a link, it reads
  `applied.json` behind it to make that list; it does not read an `applied.json` that is a link.
  `--remove-links` removes the links themselves, never what they point to.
- Reports contain a hashed project id, never paths; tool output is redacted for
  local paths and common credential shapes before it is written.

## Layout

```text
eqk/                CLI (inspect, plan, apply, verify, revert), profiles/, templates/
schema/             quality-result.v0.2.schema.json — the data contract (v0.1: reports of eqk 0.1.x)
skills/quality-adoption/   Agent Skill + eval cases (also the `eqk` plugin)
plugins/eqk-guard/  optional Claude Code hook
.claude-plugin/     marketplace file that lists both plugins
examples/           python-new, python-existing, typescript-web, docs-basic
tests/              unit + P0 acceptance tests (real tools, temp git repos)
scripts/poc_evidence.py    regenerates docs/poc-evidence/
docs/               ADRs, tool survey, PoC report, limitations, roadmap
```

## Running the tests

```bash
python -m unittest -v tests.test_unit tests.test_acceptance tests.test_eqk_guard
```

Acceptance tests need ruff, pytest, mypy, tsc, node/npm and markdownlint-cli2 on
`PATH`; a missing tool makes the matching test **skip** with the reason.

## License

[Apache License 2.0](LICENSE). Contributions are accepted under the same
license (Apache-2.0 §5).
