---
name: quality-adoption
description: Run, add, or remove lint/type/test quality checks (ruff, mypy, pytest, tsc, npm test) in a Python, TypeScript or docs repository with engineering-quality-kit (eqk), and report evidence-backed results. Before anything runs, eqk inspect shows which tools the repository brings along and where they come from, and every conftest.py pytest would load.
when_to_use: >-
  Use whenever the user asks to run, verify or report a repository's lint, type or test checks,
  even when nothing needs setting up and eqk is not mentioned, including a repository they did not
  write: one someone sent them, a downloaded or cloned project, a PR branch to review. Use it instead
  of running ruff, pytest, mypy or npm test yourself: tests, conftest.py, tool plugins and tools
  committed in .venv or node_modules are the repository's own code, and running them directly
  executes it before anyone has looked at what will run. Also use it to set up quality gates in an
  existing project without breaking its config, to answer whether a repository passes its checks,
  or to remove the kit. Example requests: "run the quality checks", "someone sent me this repo,
  check it", "does this pass lint and tests?", "set up linting for this repo",
  "幫這個 repo 跑品質檢查". Not for: writing or fixing tests, fixing lint or type errors,
  re-running a single test while editing code, or reading code without running anything.
metadata:
  version: 0.1.10
  requires: eqk >= 0.3.0, Python 3.11+
---

# Quality adoption

`eqk` does the deterministic work (detect, plan, create files, run tools, write the report).
Your job is judgment: pick a profile, read the plan, explain trade-offs, and report
the evidence honestly.

## Hard rules (the contract — everything else is your call)

1. Run `eqk inspect` before changing anything. Do not apply on a dirty working tree
   unless the user agrees; eqk's changes should be reviewable on their own.
2. Before `eqk apply --yes`, list every file action from `eqk plan`, including each `keep` line
   and its reason, and get a go-ahead. Say that `apply` only creates the files marked `create` and
   changes no existing file. The rest of the plan may be summarized.
3. Report verification exactly as the JSON report says. `incomplete`, `unavailable`,
   `not_run` and `unknown` are **not** passes; never summarize them as "checks pass".
4. Do not install tools, reformat code, delete existing tests/rules, or edit CI or
   merge settings as part of adoption. If one of those would help, propose it as a
   separate step with its impact.
5. Do not paste report content containing paths or secrets into public places; the
   report is already redacted, raw tool output may not be.
6. **Links and crafted state.** When eqk refuses because of a symlink, a path outside the
   repository, or an invalid `.quality/eqk.json` / `.quality/applied.json`, or when `eqk revert`
   ends with "Not finished" because of a link: stop. Show the user eqk's message, where the link
   leads and which files eqk lists behind it, and explain that the repository may have been
   crafted to make tools write or delete elsewhere.
   - Relay the choices eqk prints without recommending one. Do not suggest other ways to delete
     or move the link or the files behind it.
   - Do not delete, rewrite or move those files, and do not use `--remove-links` or `--force`,
     until the user explicitly chooses that.
   - When asked to remove the kit, run `eqk revert` on the repository itself even if you have
     seen a link: it does not follow links. Do not try it on a copy; a copied link can still
     lead to the real target. **This needs eqk 0.1.1 or newer (`eqk --version`).** With an older
     version, do not run `revert` when `.quality` is or contains a link: stop and say so.
7. **Running the project's code.** `eqk verify` runs the project's code: its tests, tool plugins and
   configs that run code (mypy plugins, ESLint configs), and the tools in its `.venv`, `venv` or
   `node_modules`. Skipping the tests does not avoid all of that. When the repository brings its own
   tool (origin `committed` or `suspect`), `eqk verify` runs no check and reports `incomplete` unless
   `--no-repo-tools` or `--use-repo-tools` is passed.
   - Being asked to run or report the checks is a go-ahead. Being asked only to set up or remove
     the kit is not: ask for `verify` together with the plan and say that it runs the project's code.
   - **Stop and ask first, even when checks were requested, only when** the user says the
     repository comes from someone else or is not trusted, `eqk inspect` warns that the repository
     brings its own tool (origin `committed` or `suspect`), or eqk refused because of crafted state
     (rule 6). An `unknown` origin alone is no reason to stop: run, and name the repository's own
     tools that ran (`tool.source` in the report).
   - When you stop, name what would run (inspect's `repo` paths, the tests and the `conftest.py`
     files in `python_conftest`) and offer, in this
     order: (1) run nothing; (2) `eqk verify --no-repo-tools --skip <test checks>`: the user's own
     tools, no tests, so the result is `incomplete`. This still runs repository code where a check
     loads it: mypy plugins, ESLint configs written in JavaScript, npm scripts. Name the checks
     that may do so (`py.types`, `ts.lint`, `js.test`, where the plan lists them as applicable);
     eqk does not tell whether a plugin or a JavaScript config is set up, so say that too, and skip
     them as well if the user wants nothing of the repository's to run; (3) `eqk verify --no-repo-tools`: the tests still run the repository's
     code, and npm scripts still use its `node_modules/.bin`; (4) run it as it is: `eqk verify`, or
     `eqk verify --use-repo-tools` when the repository brings its own tool. Recommend nothing beyond
     (1). For (2) and (3), say which checks would have no tool (`available_without_repo_tools`, or
     `eqk plan --no-repo-tools`); do not install any.
   - `--no-repo-tools` and `--use-repo-tools` are the user's choice, not yours: when eqk reports
     that it ran nothing because the repository brings its own tools, stop and ask as above. Do not
     run the checks, the tests or the tools yourself instead.
   - Ask once per repository in a conversation: a yes covers later runs with the same options.
     Never record that consent in the repository.
   - Do not describe a protection, such as a sandbox, as making it safe unless you have checked
     what it prevents.
8. **Facts from output only.** State facts about tools, files and results only as a command's
   output shows them. If you have not checked something, say so instead of guessing; a wrong fact
   can change what the user decides.

## Commands

If `eqk` is not installed, use `python -P -m eqk` instead. Never drop the `-P`: without it,
Python can run files from the repository you are checking before eqk starts.

```bash
eqk inspect [PATH] [--json]
eqk plan    [PATH] --profile {minimal|python-data|typescript-web|docs} [--no-repo-tools|--use-repo-tools] [--json]
eqk apply   [PATH] --profile NAME --yes
eqk verify  [PATH] [--profile NAME] [--skip ids] [--only ids] [--no-repo-tools|--use-repo-tools] [--json]
eqk revert  [PATH] [--remove-links] [--force]
```

Exit codes: 0 pass · 1 gate failed · 2 incomplete · 3 not applied · 4 usage/state error ·
5 internal eqk error (report it as an eqk bug, never as a quality result) ·
130 in a shell (−2 from `subprocess`) interrupted by Ctrl+C, 143 stopped by SIGTERM: no
report was written, so there is no result.

**Time limits.** `verify` allows 900 s per check. If your own commands are cut off sooner, pass
`--timeout SECONDS` below your limit: a check that times out is reported as `unknown`, while a
killed `eqk` leaves no report at all. Split long runs with `--only`, one check at a time; each
such run is `incomplete` overall, so report the single checks, not an overall pass.

## Choosing a profile

`inspect` suggests one. Prefer `minimal` for an existing repo with no prior gates
(progressive adoption); a language profile adds non-blocking (`info`) signals.
If a gate tool is missing, say which and give the install hint from the report;
offline or locked-down environments are expected — report, don't work around.

## Reading results

- Overall `fail`: list the failing gate checks with their first errors and the
  evidence log path (`.quality/evidence/<run>/<check>.log`).
- Overall `incomplete`: name each gate without a passing result and why
  (`unavailable` tool, `not_run` by `--skip` or because the repository brings its own tools,
  `unknown` e.g. no tests collected).
- `warning` comes from non-gate checks (format, types); mention, don't block.

## Undo

`eqk revert` removes exactly the files eqk created. Files a human edited after apply are kept and
listed; tell the user which ones. A kept file may be the user's own, so do not use or recommend
`--force`: say that it would delete those files, and let the user check them and decide. Nothing is
deleted through a link in `.quality` (rule 6).

Do not delete `.quality` or any of eqk's files by hand, and do not offer to: `applied.json` is the
only record of what eqk created. When the user has dealt with a kept file (deleted it, or decided
to keep it outside eqk), run `eqk revert` again; it then finishes.
