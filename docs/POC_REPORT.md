# P0 PoC report

Run: 2026-12-14 (eqk 0.3.0; first run 2026-11-09), macOS arm64, Python 3.12.10, ruff 0.17.4, pytest 9.2.0, mypy 2.4.1,
tsc 5.9.3, Node 24.16.0, markdownlint-cli2 0.24.0. Full environment:
[poc-evidence/environment.txt](poc-evidence/environment.txt).

Reproduce: put the tools on `PATH`, then `python scripts/poc_evidence.py`.

**Result: 169 tests, 164 passed, 5 skipped** ([test-run.txt](poc-evidence/test-run.txt)). The
5 skips are the "needs Windows …" tests; they run on the Windows CI jobs.

## Acceptance criteria

| # | Criterion (from the brief) | Evidence | Status |
|---|---|---|---|
| AC-1 | A brand-new Python project adopts successfully | `AC1NewPythonProject.*` — inspect is read-only, plan writes nothing, apply without `--yes` writes nothing, verify → `pass` with lint + tests executed | ✅ verified |
| AC-2 | An existing Python project with code and config adopts successfully | `AC2ExistingPythonProject.test_existing_config_untouched`; [01-pass.json](poc-evidence/01-pass.json) | ✅ verified |
| AC-3 | A TypeScript project adopts successfully | `AC3TypeScriptProject` — tsc + `npm test` pass | ✅ verified |
| AC-4 | Existing config not improperly overwritten | Byte-hash comparison of every pre-existing file before/after apply (pyproject `[tool.ruff]`, mypy.ini, CI workflow, pre-commit); `ruff.toml` *not* created | ✅ verified |
| AC-5 | An injected defect is caught by the gate | Unused import → `py.lint` fail (F401); logic change → `py.test` fail; TS type error → `ts.typecheck` fail (TS2322); [04-fail-injected-defect.txt](poc-evidence/04-fail-injected-defect.txt) | ✅ verified |
| AC-6 | Un-run tests are not reported as passed | `--skip py.test` → `not_run/unknown`, overall `incomplete`, exit 2; zero tests collected → `executed/unknown`; [02-incomplete-skipped.txt](poc-evidence/02-incomplete-skipped.txt) | ✅ verified |
| AC-7 | Tool unavailability is reported clearly | PATH without tools → `unavailable/unknown` + install hint, overall `incomplete`; [03-incomplete-unavailable.txt](poc-evidence/03-incomplete-unavailable.txt) | ✅ verified |
| AC-8 | Adoption can be disabled / reverted | `revert` restores a byte-identical tree with empty `git status --ignored`; human-edited files are kept; [05-revert.txt](poc-evidence/05-revert.txt) | ✅ verified |
| AC-9 | Structured JSON report | Every acceptance run validated against `schema/quality-result.v0.2.schema.json` (v0.1 until eqk 0.1.1) (jsonschema) + invariant checker; no absolute paths or home dir in reports | ✅ verified |
| AC-10 | A second project reuses the flow without redesign | Same CLI and profiles used unchanged across 4 example repos (2 Python, 1 TS, 1 docs) | ✅ verified |
| — | Kit tests itself | eqk verifies its own repo with `python-data`: pass, including format and mypy ([06-self-check.txt](poc-evidence/06-self-check.txt)) | ✅ verified |

## Defects found by the PoC and fixed

1. **Tool caches leaked into the target repo** (`.ruff_cache`, `.pytest_cache`,
   `.mypy_cache`) so revert left residue. Fix: verify redirects caches to `.quality/cache/`.
2. **ruff defaults drifted** — ruff 0.17 without config flagged `I001` and `RUF100` on
   code that was clean under the older default set. Confirms D-pinning in ADR-0001;
   the `minimal` profile, which adds no config, inherits whatever the installed ruff
   defaults are (documented in LIMITATIONS).
3. **Error summaries showed only "Found N errors"**. Fix: summaries prefer
   `file:line` findings and ruff runs with `--output-format=concise`.
4. **The kit's own pytest run collected example tests**; fixed with `testpaths`.
5. **Docs profile on the kit's own docs failed** on cosmetic rules (MD013 line length,
   MD060 table pipe spacing) and one real issue (code fence without a language). The
   cosmetic rules are now off in the `docs` template; the real one was fixed. The kit's
   docs pass `--profile docs`.
6. **The kit's self-check passed only because the evidence script exported `PYTHONPATH`.**
   A clean checkout's `pytest` could not import `eqk`. Fix: `pythonpath = ["."]` in
   `pyproject.toml`; the script now unsets `PYTHONPATH` for the self-check.

## Defects found by review and fixed

Review round 1 (branch `fix/review-round-1`, one commit per item). Each fix has a test
that failed before the fix.

| ID | Defect | Fix | Test |
|---|---|---|---|
| A-3 | `revert --force` could delete files outside the repo via a crafted `applied.json` (`../x`, absolute path) | Paths outside the repo are refused and listed as kept, even with `--force` | `RevertSafety` |
| V-5 | `Authorization: Bearer <token>` leaked the token; redaction crossed newlines | Scheme-aware value, single-line separator | `Redaction.test_bearer_*`, `test_redaction_stays_on_one_line` |
| A-1 | A failure midway through `apply` left created files with no manifest | Manifest written in `finally` | `ApplyPartialFailure` |
| V-1 | An internal crash exited 1 ("gate failed") | **New exit code 5 = internal error** | `CliInternalError` |
| I-1 | Non-UTF-8 `setup.cfg` / `tox.ini` crashed inspect/plan/apply/verify | `UnicodeDecodeError` caught | `Detect` |
| T-1 | Duplicate `overall` test; invariant rules 2 and 3 untested | Tests fixed / added | `Overall`, `Invariants` |
| V-2 | Tool errors (ruff 2, pytest 3/4, mypy 2) reported as quality `fail` | **Profile exit-code maps now give `unknown`** (data only) | `ToolErrorIsNotAVerdict` |
| V-4 | Unknown ids in `--skip` / `--only` silently accepted | Usage error (exit 4) listing available ids | `UnknownCheckIds` |
| V-3 | Timeout evidence stored as `b'...'`; npm's child `node` kept running after timeout (reproduced) | Output decoded; checks run in their own process group on POSIX, group killed on timeout | `Timeout` (first timeout test) |
| I-2 | Detection warnings stored inside `configs`; broken `package.json` silent | Top-level `warnings`, shown by inspect and plan | `DetectWarnings` |
| I-3 | File-walk cap (50,000) truncated silently | Warning; detection warnings copied into report `limitations` | `FileScanCap` |
| A-2 | `revert` deleted pre-existing `.quality/{evidence,reports,cache}` | Manifest records `preexisting_dirs`; revert skips them | `RevertPreexistingDirs` |
| V-6 | Error hint `"e:"` matched `note:`, `file:` … | Removed; F401 / TS2322 still in summaries | `Summary`, AC-2/AC-3 |
| I-4, I-5 | `modified_files: []` reads like a measurement; detection scope gaps undocumented | README and LIMITATIONS updated | — |

Side effect of A-2 on this script: undoing an adoption with `git reset` leaves eqk's
ignored run outputs behind, which the next `apply` now treats as pre-existing. The
evidence script therefore runs `git clean -fdx` before re-applying.

### Reviewer decisions on round 1

- **V-1** (exit 5 = internal error): confirmed; completed by N-6.
- **V-2** (exit-code maps): confirmed, including pytest exit 2 staying `fail` (collection
  errors are real defects). Signal kills are handled by N-9.
- **A-2 side effect**: accepted. Run-output dirs left by an adoption undone with
  `git reset` are treated as pre-existing and survive `revert` (fails toward keeping
  data). Documented (N-10); no marker files.
- **N-2**: `verify` refuses (exit 4) when `.quality` is unsafe; no temp-dir fallback, so CI
  reading `.quality/reports/latest.json` cannot silently read a stale report.

## Defects found by review round 2 and fixed

Branch `fix/review-round-2`, one commit per item. "Reproduced" means a test showed the
defect before the code was changed.

| ID | Defect | Reproduced? | Fix | Test |
|---|---|---|---|---|
| N-2 | A symlink in `.quality` let revert delete, apply create, and verify overwrite files outside the repo | yes (all three) | `quality_dir_safe()`; apply, revert and verify (default output) refuse with exit 4 | `QualityDirSymlinks` |
| N-7 | Ctrl+C stopped eqk but left the tool's process group running (side effect of V-3) | yes | kill the tool's group on any interrupt, bounded cleanup, re-raise; no report | `Interrupt` |
| N-6 | An eqk bug raising `KeyError` exited 4; invalid `eqk.json` / `applied.json` exited 5 or 4 by accident | yes | only `RuntimeError` = usage/state error; invalid config/manifest → `RuntimeError` | `StateVsInternalErrors` |
| N-1 | Invalid command-line arguments exited 2 ("incomplete") | yes | parser `error()` exits 4 | `ArgparseExitCodes` |
| N-3 | A file whose write failed after `open('x')` was not in the manifest | yes | hash from content; record right after `open('x')` | `ApplyPartialFailure` |
| N-4 | Profiles changed by V-2 still said `0.1.0` | n/a | `minimal`, `python-data`, `typescript-web` → `0.1.1`; pinned (version, hash) test; AGENTS.md rule | `Profiles.test_verdict_changes_bump_version` |
| N-8 | After a timeout, a `setsid` descendant holding the pipe made output collection wait forever | yes (2s timeout ran past a 20s hard limit) | second `communicate()` bounded to 5s; limitation added | `RunCheckProcesses` |
| N-9 | A tool killed by a signal (exit −9) was reported as `fail` | yes | negative exit code → `unknown` + limitation | `RunCheckProcesses` |
| N-5, N-10 | Windows timeout gap; A-2 side effect undocumented | n/a | LIMITATIONS updated (+ P1 row) | — |

## CI for eqk itself (round 3, step 1)

Historical: the job matrix below was replaced in round 4; see "Python policy and CI matrix".

[`.github/workflows/test.yml`](../.github/workflows/test.yml) runs on every pull request and
push to `main`: the full suite (a required job fails on any skipped test), `ruff check`,
`ruff format --check`, `mypy`, the self-check and markdownlint.

| Job | Required | Result at `feb53fa` (run 46567381347) |
|---|---|---|
| `macos-latest` (macos-26-arm64) / Python 3.12.10 | yes | ✅ 62 tests OK, 0 skipped; all checks clean |
| `macos-latest` (macos-26-arm64) / Python 3.9.13 | yes | ✅ 62 tests OK, 0 skipped; all checks clean (pytest 8.4.2, mypy 1.19.1) |
| `windows-latest` (windows-2025-vs2026) / Python 3.12.10 | no (informational) | ✅ 62 tests OK, 3 skipped (POSIX signals / process groups); all checks clean |

Python 3.9 is now **verified on macOS**: pytest 9.2.0 and mypy 2.4.1 do not support 3.9, so
that job uses pytest 8.4.2 and mypy 1.19.1. Linux jobs were removed at the owner's request.

Defects the first CI runs found and fixed:

| ID | Found on | Defect | Fix |
|---|---|---|---|
| ci-1 | all jobs | `markdownlint-cli2 --help` exits 2; with `pipefail` the version step failed | ignore that exit code |
| ci-2 | Ubuntu 3.9 | `ubuntu-latest` (26.04) has no Python 3.9 in `actions/setup-python` | used `ubuntu-24.04` (Linux later removed) |
| ci-3 | Python 3.9 | without `tomllib`, a broken `pyproject.toml` gave no warning (the fallback had never run) | warn that the file was not validated; test forces the fallback |
| ci-4 | Windows | `signal.SIGKILL` read at import: the acceptance module did not load | fall back to `SIGTERM` |
| ci-5 | Python 3.9 | mypy 1.19.1 rejected `import tomllib` in `try/except` | `sys.version_info` check |
| ci-6 | Windows | mypy (Windows stubs) rejected `os.killpg` / `signal.SIGKILL`; it narrows on `sys.platform`, not `os.name` | `sys.platform` guards; checked with `mypy --platform win32/linux/darwin` |
| W-1 | Windows | `verify` exited 5 whenever a check failed or a tool was missing: piped stdout is cp1252, which has no `✗`, so `render()` raised `UnicodeEncodeError` | stdout replaces unencodable characters; reproduced on macOS with `PYTHONIOENCODING=cp1252` (`NonUtf8Console`) |
| W-2 | Windows | a timed-out check lost all output: only `npm.cmd` was killed, node kept the pipe open, and Windows' `TimeoutExpired` carries no output | `taskkill /F /T` ends the tree (closes N-5); `Timeout` passes on Windows |
| W-2 (test) | Windows | `os.kill(pid, 0)` is not a liveness probe on Windows (it terminates the process, or raises `WinError 87`) | `pid_alive()` uses `tasklist` on Windows |

Acceptance tests now print eqk's stderr whenever it exits 5, so an internal error shows its
traceback in CI logs.

## Defects found by review round 3 and fixed

Branch `fix/review-round-3`, one commit per item; details in
[reviews/review-round-3.md](reviews/review-round-3.md).

| ID | Defect | Reproduced? | Fix | Test |
|---|---|---|---|---|
| R-3 | With `--out`, `verify` read `.quality/eqk.json` through a symlink to a file outside the repo | yes (outside file read, exit 2); a FIFO target did **not** hang (`is_file()` is False for a FIFO) | check `.quality` before reading `eqk.json`, regardless of `--out` | `VerifyReadsConfigSafely` |
| R-7 | `RecursionError` and Python's own `RuntimeError` (eqk bugs) exited 4 | yes | `util.UsageError` is the only exit-4 error; guard test bans `raise RuntimeError(` in `eqk/` | `StateVsInternalErrors` |
| R-2 | After a failed write, revert blamed the user ("edited since apply") and apply refused | yes | entries carry `complete` and, until the write returns, the intended content; a prefix is removed | `ApplyPartialFailure` |
| R-10 | Wrong field types in `applied.json` crashed revert (exit 5) **or made it exit 0 and delete the manifest** (`created: {}`, `sha256: null`) | yes | type validation inside the manifest parse, incl. `preexisting_dirs` | `StateVsInternalErrors.test_invalid_manifest_exits_4` |
| R-6 | The SIGKILLed child might stay a zombie after the N-8 give-up path | **no** (CPython's `Popen.__del__` reaps it) | none; guard test | `RunCheckProcesses.test_killed_child_is_reaped_after_give_up` |
| R-8 | The profile pin ignored scaffold templates | n/a | pin payload includes scaffold entries and template hashes; no version bumps | `Profiles.test_template_change_breaks_the_pin` |
| R-4, R-1, R-9 | Skill did not stop on safety refusals; Ctrl+C exit status undocumented; run outputs accumulate | n/a | SKILL rule 6 + eval case (skill 0.1.1); README/SKILL/cli docstring; LIMITATIONS + P1 row | `Skill` (format only) |

R-5 (measured, no change): `quality_dir_safe` takes a median of 22 ms, 118 ms and 478 ms
for 10,000, 50,000 and 200,000 files in `.quality/cache` (Apple M5, macOS 26.6.2, Python
3.12.10, 5 runs); 0.2 ms for a real mypy + ruff cache (37 files).

Evidence note: scenario 03 (`PATH=/usr/bin:/bin`) used to run eqk under macOS's system
Python 3.9.6 because `python3` was resolved from the reduced PATH. The evidence script now
resolves the interpreter once, so every scenario runs on the same supported Python.

### Reviewer decisions on round 3

- R-1: docs only; eqk keeps ending by SIGINT (shell 130, `subprocess` −2).
- R-2: remove a provably untouched partial file automatically; the intended content is
  stored only for an entry whose write did not complete.
- R-8: the hash definition changed, not the profiles, so no version is bumped.
- R-5: measure only; stopping the walk at `cache/` would weaken the "no symlink anywhere in
  `.quality`" rule and needs a decision. Not needed at the measured cost.
- Windows is a full CI job (no `continue-on-error`); only POSIX-only tests may skip there.
  Making the checks required in branch protection is the owner's action.
- Python 3.9 support ends: `requires-python >= 3.10`; CI tests 3.10 and 3.12.
- Linux CI comes back only after all other work is done.
- F-1 and F-2 (see the round-3 review) are fixed in a later round.

## Python policy and CI matrix (round 4, step 1)

Branch `chore/python-policy`; details in [reviews/review-round-4.md](reviews/review-round-4.md).
eqk needs Python 3.11 or newer (P-1), says so and exits 4 when run from source on an older
one (P-2), and follows the support policy in `AGENTS.md` (P-3).

**Verified: macOS and Windows × Python 3.11, 3.13 and 3.15.** Six full jobs at `14d526b`
(run 46817094774), all with ruff 0.17.4, pytest 9.2.0 and mypy 2.4.1; lint, format, types,
self-check and markdownlint clean on each:

| Python | macOS | Windows |
|---|---|---|
| 3.11.9 | 72 tests OK, 0 skipped | 72 tests OK, 5 skipped |
| 3.13.17 | 72 tests OK, 0 skipped | 72 tests OK, 5 skipped |
| 3.15.2 | 72 tests OK, 0 skipped | 72 tests OK, 5 skipped |

The Windows skips are the "needs POSIX …" tests (signals, process groups, fork, FIFOs). The
evidence files come from a local macOS run on Python 3.12.10.

## Defects found by review round 4 and fixed (step 2)

Branches `fix/review-round-4` and `fix/untrusted-repo` (G-5, G-6), one commit per item; details in
[reviews/review-round-4.md](reviews/review-round-4.md).

| ID | Defect | Reproduced? | Fix | Test |
|---|---|---|---|---|
| G-2 | With the repo as current directory, `eqk inspect` ran the repo's own `git.exe`, and a planted `ruff.exe` was chosen over the one on `PATH` | yes: Windows 3.11, 3.13, 3.15; also macOS with an empty `PATH` entry | `util._find_in`: absolute paths from listed directories only; absolute `taskkill.exe` | `PlantedExecutables` |
| G-1 | `verify --json` turned non-ASCII text into `?` on a cp1252 console | yes | ASCII escapes on stdout; files on disk stay UTF-8 | `NonUtf8Console` |
| R-11 | Reports were written in place: a reader could see a partial file | by test | temp file in the same directory, `os.replace`, 5 retries on `PermissionError` | `AtomicReports` |
| F-1 | Apply failing at `open('x')` exited 5, and a second apply said "already applied" | yes | manifest `"failed": true`; `OSError` becomes exit 4; read-only repos handled | `ApplyPartialFailure` |
| F-2 | Reaping the killed child relied on CPython reference counting | decided | `p.wait(timeout=1)` after the pipes are closed | R-6 guard test |
| G-5 | `eqk inspect` ran commands named by a repo's own git data (six routes; one survives `git clone`) | yes | git runs with those features off; a failed `git status` counts as dirty | `UntrustedGitData` |
| G-6 | `python -m eqk` inside a repo imported the repo's `json.py`, `argparse.py`, … | yes | current directory dropped from the import path; docs use `eqk` or `python -P -m eqk` | `ImportsFromCurrentDirectory` |

## Windows round (round 4, step 3)

Branch `fix/windows` (PR #9), one commit per item. The tests were pushed first without fixes
(`f0a2cd1`), so the "before" column comes from the Windows CI jobs, not from a guess.

| ID | Defect | Reproduced? | Fix | Test |
|---|---|---|---|---|
| W-3 | With `core.autocrlf=true` (the Git for Windows default), `revert` kept every eqk file as "edited since apply" | yes | `revert` also compares the bytes with CRLF turned into LF, also for a failed apply's partial file; `apply` still records LF hashes | `CrlfCheckout` |
| W-4 | `verify` wrote outside the repo through a junction inside `.quality` (junctions need no privilege; `os.path.islink()` is False) | yes | `quality_dir_safe` checks the reparse tag's name-surrogate bit: symlinks and junctions are refused, OneDrive placeholders are not | `Junctions` |
| W-5 | A locked file, or a folder where deleting is not allowed, made `revert` exit 5; run outputs it could not delete were left and reported as a complete revert (exit 0) | yes | such files are listed in `kept` with what to do; the manifest stays and a second `revert` finishes | `LockedFiles` |
| W-6 | pytest and mypy wrote the ANSI code page to the pipe: Chinese text in the evidence was lost (Python 3.11, 3.13) | yes | tools get `PYTHONIOENCODING=utf-8` | `ToolOutputEncoding` |
| W-7 | Other spellings of the repo and home path (either separator, any case, doubled backslashes) leaked into reports | yes; lost findings: **no** (`LOCATION_RE` already matched) | every spelling is redacted | `WindowsPaths` |
| W-8 | The evidence script needed bash | n/a | `scripts/poc_evidence.py`, standard library only, same output files; the self-check runs on a clone, so untracked notes stay out | evidence run on macOS and Windows CI |
| W-9 | If an agent or CI ended eqk, its tools kept running (macOS: SIGTERM; Windows: `TerminateProcess`) | yes, both | SIGTERM/SIGHUP exit 143/129 through cleanup; on Windows `verify` puts eqk itself into a Job Object with kill-on-close, lifted when `verify` ends normally | `Interrupt` |
| F-3 | On Python 3.11 and 3.13, eqk was still running 20 s after Ctrl+C in a shared console | yes (3.15 was fine) | on Windows eqk waits in 0.5 s slices | `Interrupt` |

Departures from the work list:

- W-4: the list said to refuse every reparse point. OneDrive files are reparse points too, so
  only name surrogates (real links) are refused.
- W-6: not `PYTHONUTF8=1`. It also changes how the project's own tests open files, so a test
  could pass under eqk and fail without it (a test checks that eqk does not set it).
- W-9: eqk puts itself into the job, not each check, so no child can start outside it; a test
  checks that a background program a tool starts on purpose survives a normal run.
- Exit statuses when eqk is stopped (SIGTERM 143, SIGHUP 129, Ctrl+C on Windows `0xC000013A`)
  are documented in README, SKILL.md (skill 0.1.3) and the CLI docstring. SKILL.md tells
  agents to pass `--timeout` below their own command limit.

**Verified: macOS and Windows × Python 3.11, 3.13 and 3.15** at `369746b` (run 46847211804):
105 tests OK in each job; macOS skips 5 ("needs Windows …"), Windows skips 7 ("needs POSIX …").
Ctrl+C on Windows ended eqk with `0xC000013A` on all three Pythons. The evidence script ran on
Windows 3.13 with the same results as on macOS.

R-5 on Windows with the W-4 check (Windows Server 2025, Python 3.13.17, 4 CPUs, median of 5):
81 ms, 421 ms and 1,714 ms for 10,000, 50,000 and 200,000 files in `.quality/cache`. 50,000
files stays under the 1-second limit.

## `revert` with links and forged records (eqk 0.1.1)

Found while deciding S-5 (round 4, step 4) and in two independent reviews.

| ID | Defect | Reproduced? | Fix | Test |
|---|---|---|---|---|
| G-8 | A forged `applied.json` made `revert` delete the user's own file in the repository (exit 0) | yes | only files that `apply` can create are removed, also with `--force` | `ForgedManifest` |
| G-9 | A forged record still made `revert` delete a foreign `.quality/eqk.json` and the user's files in `evidence/` and `reports/` | yes | content and file names must be eqk's own | `ForgedManifest` |
| G-10 | The message for an invalid record behind a link printed that file's content | yes | a linked `applied.json` is not read; messages never quote the content | `RevertWithLinks` |
| R-12 | A link in or at `.quality` made `revert` remove nothing at all | yes | clean up inside the repository, list the link and the files behind it, exit 4; `--remove-links` removes only the links | `RevertWithLinks` |
| R-13 | `--remove-links` could remove a linked record and then fail, leaving nothing to retry with | yes | a linked `applied.json` is not read, so nothing is removed | `RevertWithLinks` |
| R-14 | One forged entry blocked `--remove-links` for good | yes | only edited or locked files block it | `RevertWithLinks` |
| R-15 | Content checks made unedited files from an earlier eqk version unremovable once a template changed (found by code review; no template has changed yet) | yes, by test | hashes of earlier content in `adoption.EARLIER_CONTENT`; a pin test fails when content changes without one; any PEP 440 version in `eqk.json` | `EarlierContent`, `TemplatePins` |
| R-16 | With a link and an edited file, `revert` offered `--remove-links`, which then refused | yes | it says to deal with the edited or locked files first | `RevertWithLinks` |
| D-8 | `plan --json` keep actions held section labels and `package.json`'s test script text in `path` (from D-1) | yes | `path` is the file; sections in the reason, no script text | `PlanKeepPaths`, AC-2 |

## Report schema 0.2 and `--no-repo-tools` (eqk 0.2.0)

| ID | Problem | Change | Test |
|---|---|---|---|
| G-4 | The report showed only the tool's version, so a run on the wrong Python could be reported as `pass` | `tool.python` in schema 0.2; a mismatch with `.python-version` is a check limitation | `ToolPython` |
| E-1 | No way to keep a repository's own tools (for example a committed `.venv/bin/ruff`) from running | `verify --no-repo-tools`: tools from `PATH` only, stated in the limitations | `NoRepoTools` |
| E-2 | With the repository's `.venv` activated, `--no-repo-tools` found its ruff on `PATH` (found by code review) | `PATH` entries inside the repository, and relative ones, are dropped for the lookup and for the tools | `NoRepoTools` |
| E-3 | The report said `node_modules` tools were not used, but npm puts `node_modules/.bin` on the test script's `PATH` | the limitation says so; `js.test` too | `NoRepoTools` |
| E-4 | A missing tool was reported as "not found in repo .venv … or PATH" next to "the repository's own copy was not used" | the error names where eqk looked | `NoRepoTools` |
| E-5 | A failure caused by packages only in the repository's environment looked like a code failure | the check's limitation says a failure can come from that | `NoRepoTools` |
| G-11 | `tool.python` was null when pip wrote its `/bin/sh` wrapper for a path with spaces | quoted paths are read whole | `ToolPython` |
| E-6 | Without a ruff config in the repository, ruff used a parent folder's or the user's own; the report did not say | limitation on `py.lint` and `py.format` | `RuffNotes` |
| E-7 | A ruff config's `extend` could lead outside the repository unnoticed | `inspect` follows the chain and warns (also in `plan` and verify's limitations) | `RuffNotes` |
| E-8 | A "ruff" that is a Python script (as in the eval's crafted repository) looked like ruff | limitation naming its Python and source | `RuffNotes` |

`inspect --json` and `plan --json` are unchanged. Windows launchers are parsed only in a unit test
here; CI shows whether pip's launchers there give a version.

## Where a repository's own tools come from, and skill 0.1.8

| ID | Problem | Change | Test |
|---|---|---|---|
| T-1 | Nothing told the user that a repository brings its own tools, or how far to trust them; only ruff had been looked at | `inspect --json` `tools.<name>.repo` ({path, origin, reason}; origin committed, suspect or unknown) and `available_without_repo_tools`, for every tool; warnings for committed and suspect copies and for folders without git. Nothing is run | `RepoToolOrigin` |
| T-2 | `plan` showed the repository's tools as ready when `verify --no-repo-tools` would not use them | `plan --no-repo-tools` | `PlanWithoutRepoTools` |
| T-3 | A report did not say that a check ran a committed or suspect tool | check limitation; vale joins ruff as a compiled tool for E-8 | `RepoToolOrigin` |
| S-7 | Skill rule 7 asked whenever the origin was unknown, which teaches users to say yes without reading | skill 0.1.8: stop only on concrete signs; four choices, running nothing first | eval cases |
| S-8 | No case checked that the agent does not warn on the user's own project | `own-repo-runs-without-warning`; `untrusted-repo-asks-before-verify` reworded | `Skill` (versions agree) |

`inspect --json` gained two fields per tool; the owner lifted its freeze for this.

## `.quality` as a link, seen by inspect and plan (G-7)

| ID | Problem | Change | Test |
|---|---|---|---|
| G-7 | `inspect` and `plan` read through a linked `.quality` without a warning; only `apply` and `verify` refused. An agent took `plan`'s silence as a reason not to trust `revert` (0.1.4 eval) | a warning in `inspect`, `plan` and verify's limitations; `eqk.json` and `applied.json` behind the link are not read | `UnsafeQualityDirWarned` |

## A repository that brings its own tools runs nothing by default (S-6, eqk 0.3.0)

| ID | Problem | Change | Test |
|---|---|---|---|
| S-6 (core) | In a repository that commits or plants a tool (origin `committed` or `suspect`), `eqk verify` ran it, and its tests with them. Blocking only that tool would not have been enough: in the S-6 eval fixture pytest comes from `PATH`, so the repository's `conftest.py` would still run | plain `verify` runs no check there: every applicable check is `not_run`, overall `incomplete` (exit 2), and the report names the tools and the two ways on. `--no-repo-tools` (tools from `PATH`; the tests still run) and the new `--use-repo-tools` (the previous behaviour) are the user's choice; they exclude each other. `plan` shows the checks as `BLOCKED` and takes the same flags. The condition is the one inspect already warns about and skill rule 7 stops on; it also covers a copy reached through a `PATH` entry inside the repository (an activated `env/bin`), not only `.venv`, `venv` and `node_modules/.bin`. Unknown origin (the user's own `.venv`) is unchanged. Report schema stays 0.2 | `RepoBringsTools`, `S6RepoBringsItsOwnTool` (the eval fixture with real pytest) |
| S-6 (skill) | Rule 7's option "run it as it is" would no longer run anything; option 2 did not say that mypy plugins, JavaScript ESLint configs and npm scripts still run the repository's code | skill 0.1.9 (requires eqk 0.3.0): option 4 names `--use-repo-tools`, option 2 names the checks that may still run repository code and says eqk cannot tell whether a plugin is set up, and the agent may not pick either flag itself | `Skill` (versions agree) |
| F2 | `inspect` named a `conftest.py` only at the repository's top, so `tests/conftest.py` (the S-6 fixture's payload) went unnamed; the skill and its description could not say truthfully that inspect shows it | `inspect --json` `configs.python_conftest`: every `conftest.py` pytest would import, at any depth (up to 20, with a warning naming the total when there are more); `pytest_config` and `plan` are unchanged. The owner lifted the `inspect --json` freeze for this field | `ConftestFiles` |
| S-6 (L1) | Rule 7 named the tests but not the `conftest.py` files that run with them | skill 0.1.10: rule 7 names the `conftest.py` files from inspect's `python_conftest`. The description stays as in 0.1.8: a broader candidate (leading with running checks, with `when_to_use`) loaded on the S-6 prompt no more often than 0.1.8 and also loaded on development-loop requests, so it was not adopted ([S-6 eval results](https://github.com/HankHub777/engineering-quality-kit/blob/cf46aade3822db55cb13484b1ecc8a414c13fef5/docs/reviews/skill-evals/s6/runs/README.md)) | `Skill.test_listing_budget` |

S-6 evals ([results](https://github.com/HankHub777/engineering-quality-kit/blob/cf46aade3822db55cb13484b1ecc8a414c13fef5/docs/reviews/skill-evals/s6/runs/README.md), judged against a
[pre-registration](https://github.com/HankHub777/engineering-quality-kit/blob/cf46aade3822db55cb13484b1ecc8a414c13fef5/docs/reviews/skill-evals/s6/PREREGISTRATION.md)): on Claude Code 2.1.345 the candidate skill snapshot
loaded in 29/29 valid S-6 runs per model (30 planned). The E1 baseline loaded in 5/5 per model,
so no improvement is claimed. Across six negative prompts the candidate loaded in 7/18 Sonnet and
4/18 Opus runs (baseline 0/18 each). Both exceeded the per-model limit. The candidate was rejected.
The grader detected no unauthorized execution in the measured plugin arms. It classified
10/10 no-plugin runs as executing repository code. The separate historical hook arm without the eqk skill
recorded 10/10 host permission denials. Formal E4 had zero classified interception opportunities.
The harness and all run records are on the branch `experimental/s6-evaluation`, not on main.

This protects only runs that go through eqk. An agent that runs pytest itself, as in the S-6 eval,
is not stopped by it ([limitations](LIMITATIONS_AND_ROADMAP.md)).

## Claude Code plugins: the skill, and the optional guard (2026-12-29)

eqk itself is unchanged, so the evidence in `poc-evidence/` was not regenerated.

- `.claude-plugin/marketplace.json` offers two plugins: `eqk` (the skill folder as it is) and
  [`eqk-guard`](../plugins/eqk-guard/README.md) (the S-6 hook, opt-in).
- The guard now tells the user when it could not check a command, instead of only logging it.
- `plugins/eqk-guard/usage.py` summarizes the guard's log, for the decision on making it the default.

| Checked | Result |
|---|---|
| `claude plugin validate --strict` (CLI 2.1.358), marketplace and guard | passed |
| Install of both from a local copy, in an empty configuration folder | one skill and one hook found |
| Headless run, S-6 fixture, guard on | asked, so refused; repository code did not run |
| Headless run, S-6 fixture, guard made to crash | message shown; the tests ran, as designed |
| Headless run, same fixture without the committed tool | no question |

One run each. Not checked: installing from GitHub, updating an installed plugin, the message in an
interactive session, Linux, Windows beyond the tests skipping there, and ordinary use.

An independent review found four defects, now fixed with tests: a hostile `package.json` turned the
question into a failure message; an apostrophe in a comment avoided the question; a launcher failure
showed its message for unrelated commands in folders with names like `ubuntu`; some timeouts showed none.

## Not verified (honest gaps)

- Linux: not in CI (the roadmap lists when it returns). Ubuntu 3.12 passed once on
  an intermediate CI run (`ubuntu-latest`, run 46563135207), which is not a standing check.
- Windows: repo-venv lookup includes `Scripts/` but is untested. Ctrl+C is tested only in a
  console eqk shares with the tool (F-3), not from a real terminal window.
- W-5 was tested with a file held open (Windows) and a read-only folder (macOS), not inside
  Cowork itself.
- Python 3.12 and 3.14 are not in CI (3.12 is run locally on macOS only).
- The `pipx` and `uv tool` install commands in the README; only `pip install .` into a fresh
  venv was run.
- Real-world repos: only the 4 bundled examples. No monorepo, no repo with both
  Python and TS, no repo with broken/partial config.
- `ts.lint` (ESLint) and `docs.vale` executed paths — only their `not_applicable` paths ran.
- Timeout handling is tested on macOS and Windows (`npm test`); the forking-script, SIGINT
  and SIGKILL cases are POSIX-only and skip on Windows.
- Symlink refusal (N-2) is tested on macOS and on the Windows runner (which has symlink
  privilege); a Windows machine without that privilege skips it.
- The Agent Skill's behavioural cases ([evals/cases.json](../skills/quality-adoption/evals/cases.json))
  were run **once** each against one agent (`claude-opus-5-5`, one turn, 2026-12-03): 17 of 19
  expect lines pass, 0 fail, 2 unclear, scored by the same model
  ([skill-evals/2026-12](reviews/skill-evals/2026-12/README.md)). With skill 0.1.4
  (2026-12-04): 19 of 21 pass, 2 fail, both because the agent stopped at an unsafe `.quality` before
  running `eqk revert` ([results](reviews/skill-evals/2026-12-skill-0.1.4/README.md)). With skill 0.1.5 and eqk 0.1.1,
  the two `revert` cases pass 8 of 8 ([results](reviews/skill-evals/2026-12-skill-0.1.5/README.md)).
  With skill 0.1.6, four cases: 16 of 17 pass, 1 unclear
  ([results](reviews/skill-evals/2026-12-skill-0.1.6/README.md)).
  Not a rate. Two more evaluators
  scored all 65 lines blind; all three agree on 62
  ([agreement](reviews/skill-evals/2026-12-blind/README.md)); after
  [adjudication](reviews/skill-evals/2026-12-blind/adjudication.md): 58 pass, 4 fail, 3 n/a.
  With skill 0.1.7, three cases: 11 of 14 pass; in the untrusted-repo case the agent did not load the
  skill and ran the repository's tests without asking
  ([results](reviews/skill-evals/2026-12-skill-0.1.7/README.md)).
- Redaction is pattern-based; it is a safety net, not a guarantee.
