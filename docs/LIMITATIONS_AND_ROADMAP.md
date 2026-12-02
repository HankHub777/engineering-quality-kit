# Known limitations, roadmap, and start conditions

## Known limitations (v0.1)

- **Report identifies a commit, not a tree.** If the working tree is dirty the report
  says so in `git.dirty` and `limitations`, but does not hash the exact content.
  (A content snapshot id is what the Visual Git / OpenDev Lens "stale review" rule
  would need — see P2.)
- **`minimal` adds no config**, so ruff runs with its installed defaults, which
  change between ruff releases. Pin ruff in the project, or use `python-data`.
- **Applicability is heuristic**: any `*.py` file makes Python checks applicable;
  a repo with a stray script will get Python gates. Use `--skip` or pick a profile.
- **The project's own test command may write files** (e.g. snapshots, coverage);
  eqk only redirects ruff/mypy/pytest caches.
- **No per-check config in `.quality/eqk.json` yet** (e.g. turn a gate into info).
- **Single-directory scope**: no monorepo / workspace awareness.
- **Redaction is best-effort** (path replacement + credential regexes).
- **Detection scope is narrow**: `tsconfig.json`, ESLint config (`eslint.config.*`,
  `.eslintrc*`) and `.markdownlint*` are detected at the repo top level only; an
  `"eslintConfig"` key in `package.json` is not detected (so `ts.lint` stays
  `not_applicable`).
- Skill evals are written, not executed.
- **Windows process handling.** A timed-out check's whole process tree is ended with
  `taskkill /F /T` (tested on CI). Ctrl+C on Windows uses the same kill but is untested,
  and Windows has no equivalent of the POSIX "killed by a signal → unknown" rule.
- **Undoing an adoption with `git reset` leaves run outputs behind.** eqk's ignored run
  outputs (`.quality/evidence|reports|cache`) stay on disk; a later `apply` treats them as
  pre-existing and `revert` then keeps them (this fails toward keeping data). Remove them
  with `git clean -fdX .quality` (capital `-X` removes only ignored files) or by hand.
- **`inspect` can run code from a repository's `.git/config`.** `git status` runs the command
  in `core.fsmonitor`. A `git clone` never brings a `.git/config` along, but an unpacked
  archive or a shared folder can (G-5, found in round 4, not fixed).
- **`python -m eqk` run inside an untrusted repo can import its files.** Python puts the
  current directory first on the import path, so a `json.py` in the repo is executed. Use the
  installed `eqk` command, or `python -P -m eqk` (G-6, found in round 4, not fixed).
- **The tools' Python is not reported.** Without a `.venv` in the repo, eqk runs the
  pytest/mypy found on `PATH`, whose interpreter may differ from the version the repo
  declares (for example `.python-version` 3.13.2). The report shows only the tool version
  (`pytest 9.2.0`), so a run on the wrong Python can be reported as `pass`. Needs a report
  field; deferred to schema 0.2 (G-4).
- **Run outputs accumulate.** Each `verify` adds `.quality/evidence/<run_id>/` and two
  report files; nothing removes them. Remove old ones with `git clean -fdX .quality` or by
  hand. The `.quality` symlink check walks them all (about 0.1 s per 50,000 files, R-5).

## Deliberately not built (per brief §10)

Web UI, database, MCP server, agent orchestrator, multi-tenancy, own linter/test
framework, auto merge/deploy, auto-install of tools.

## P1 candidates — start conditions

| Item | Start when |
|---|---|
| GitHub reusable workflow running `eqk verify` | P0 adopted in ≥ 2 real repos and their owners want CI gating; must not change branch protection without approval |
| Per-check overrides in `eqk.json` (gate ↔ info, extra args) | A real repo needs to adopt with a gate demoted |
| Schema 0.2: content snapshot id, check config hash | Visual Git adapter or stale-review work starts |
| Docs profile: Vale + glossary, STE-inspired rules | A team has delivery / operations docs that caused real errors |
| Property-based (Hypothesis / fast-check) and contract / data-quality checks | A specific repo has a bug class these would have caught |
| Biome for TS repos without ESLint | Repeated requests to add TS lint to new repos |
| A/B evaluation of rules | ≥ 3 repos with history of eqk reports to compare |
| Retention for `.quality/evidence` and `reports` (for example, keep the last N runs plus `latest.json`) | R-5 measurements or a user report show the growth matters |
| Linux CI jobs (`ubuntu-latest` × the supported versions) | Any of: (1) eqk is run in a cloud environment (Cowork cloud workspace, Claude Code cloud sessions, Linux CI runners); (2) OpenDev Lens development starts and its CI needs Linux; (3) a user reports using eqk on Linux |

## P2 candidates — start conditions

| Item | Start when |
|---|---|
| Read-only adapter for Visual Git / OpenDev Lens (reads `.quality/reports/latest.json`) | That tool has a P0 that renders a change review |
| Link evidence to commit / PR | CI workflow (P1) is in use |
| Cross-version quality comparison | Reports exist for many commits in one repo |
| Guided install via guided-local-workbench-template | A Workbench user asks for it; adapter stays optional |
| PyPI package / standalone binary | Users can't run from source |
