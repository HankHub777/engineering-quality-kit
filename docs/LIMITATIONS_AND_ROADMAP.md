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
- Skill evals were run once per case and skill version, against one model, and scored by that same
  model, then blind by two more evaluators ([agreement](reviews/skill-evals/2026-12-blind/README.md));
  runs: [0.1.3](reviews/skill-evals/2026-12/README.md),
  [0.1.4](reviews/skill-evals/2026-12-skill-0.1.4/README.md),
  [0.1.5](reviews/skill-evals/2026-12-skill-0.1.5/README.md), two cases only,
  [0.1.6](reviews/skill-evals/2026-12-skill-0.1.6/README.md), four cases only,
  [0.1.7](reviews/skill-evals/2026-12-skill-0.1.7/README.md), three cases only,
  [0.1.8](reviews/skill-evals/2026-12-skill-0.1.8/README.md)); this is not a success rate.
- The skill works only when the agent loads it. With skills 0.1.7 and 0.1.8 an agent did not load it for
  "Someone I don't know sent me this repo. Run the quality checks on it." and ran the repository's
  tests without asking, in both runs (S-6, open). Since eqk 0.3.0, `eqk verify` itself runs nothing in
  a repository that brings its own tools unless the user chooses a flag; that protects only runs that go
  through eqk, not an agent that runs the tests itself, nor a repository whose only payload is a
  `conftest.py` (nothing tells eqk it is untrusted).
  In the S-6 evals on CLI 2.1.345 the skill loaded on the S-6 prompt in every valid E1/E2 run with either tested variant,
  and a broader candidate description, not adopted, also loaded it for development-loop requests such as running one test
  ([results](https://github.com/HankHub777/engineering-quality-kit/blob/cf46aade3822db55cb13484b1ecc8a414c13fef5/docs/reviews/skill-evals/s6/runs/README.md)). The optional
  [eqk-guard](../plugins/eqk-guard/README.md) plugin asks before an agent runs such commands itself, in a
  repository that brings its own tools. It is opt-in, fails open (with a message to the user), does not cover
  Windows, and does not see a repository whose only payload is a `conftest.py`.
- `revert` removes a scaffolded file (`ruff.toml`, `.markdownlint.jsonc`) only if it matches content
  that some eqk version wrote: the current template, or an earlier one listed in
  `adoption.EARLIER_CONTENT` (a test fails when a template changes without that entry, R-15).
- `revert --force` skips the content and hash checks for the files eqk can create. If `applied.json` is
  forged, it can therefore delete the user's own `ruff.toml` or `.markdownlint.jsonc`. The message for a
  kept file says to check it first.
- `revert` deletes `.quality/cache/` as a whole: ruff and mypy choose the file names in it, so eqk cannot
  tell them from the user's files. Do not keep your own files there.
- **Ending eqk with SIGKILL on macOS leaves the tools running.** SIGTERM, SIGHUP and Ctrl+C are
  handled, SIGKILL cannot be. On Windows the system ends the tools with eqk in every case, unless
  a tool starts a process that breaks away from its job.
- **Windows has no "killed by a signal" rule.** On POSIX a tool that dies from a signal is
  `unknown`; a crashed tool on Windows returns an ordinary exit code and counts as `fail`.
- **Undoing an adoption with `git reset` leaves run outputs behind.** eqk's ignored run
  outputs (`.quality/evidence|reports|cache`) stay on disk; a later `apply` treats them as
  pre-existing and `revert` then keeps them (this fails toward keeping data). Remove them
  with `git clean -fdX .quality` (capital `-X` removes only ignored files) or by hand.
- **`python -m eqk` without `-P` is not safe inside an untrusted repo.** eqk drops the
  current directory from the import path, but Python imports `importlib`, `types`, `warnings`
  and, depending on the version, a few more (3.11: `functools`) before eqk starts, and a folder
  named `eqk` in the repo would win. Use the installed `eqk` command or `python -P -m eqk` (G-6).
- **Safe git calls need git 2.38 or newer.** Older versions ignore `safe.bareRepository`, so a
  bare repository hidden in a cloned folder can still name commands when that folder itself is
  inspected (G-5).
- **`verify` runs code from the repository by design**: its tests, its tool plugins and the
  tools in its `.venv` and `node_modules`. `--no-repo-tools` leaves out the last of these only
  (E-1, E-2), and not for npm, which puts `node_modules/.bin` on the test script's `PATH` (E-3).
  Only when the repository brings its own tool (committed or suspect) does plain `verify` run
  nothing (S-6); otherwise it runs everything above without asking.
  Only `inspect` and `plan` are meant to be safe on an untrusted repository.
- **`inspect` can say a repository's tool is suspect, never that it is safe (T-1).** A copy that
  is not committed is reported as `unknown`: it may be the user's own, or come from the
  repository anyway: a folder handed over with its `.git` (whose index the sender controls), a
  `pip install -e .` or `npm install` of the repository (whose install scripts already ran), or
  a dependency. Only committed copies, links to committed files, commands the project declares
  under a tool's name, and scripts named like a compiled tool (ruff, vale) are flagged.
- **Repositories with their own git filter drivers can show as dirty.** eqk turns off filters
  defined in the repo's own config (for example after `git lfs install --local`); the user's
  global filters keep working.
- **The tools' Python is reported, but not always.** Schema 0.2 records `tool.python`, read from
  the tool's shebang, pip's long-path wrapper or a Windows launcher; other launchers (for example
  uv's on Windows) give `null`. Only `.python-version` is compared with it, as a check
  limitation; `requires-python` is not, and a mismatch does not change the result (G-4).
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
