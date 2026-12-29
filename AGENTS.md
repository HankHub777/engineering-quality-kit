# Notes for coding agents

- Core logic: `eqk/` (stdlib only — do not add runtime dependencies).
- Profiles are data in `eqk/profiles/*.json`; prefer changing data over code.
- Any profile change that can change a verdict bumps the version of that profile and of
  every profile that extends it (`tests/test_unit.py` `Profiles.PINNED` enforces this).
- Never weaken the invariant "no evidence, no pass": it is enforced in
  `eqk/verify.py:validate_invariants` and in `schema/quality-result.v0.1.schema.json`.
- `apply` must stay create-only; existing user files are never edited.
- `plugins/eqk-guard/` runs on the system python3: Python 3.9, stdlib only, and it never imports `eqk`.
- The skill version is in `SKILL.md` and in `.claude-plugin/marketplace.json` (a test compares them);
  a changed guard needs a new version in its `plugin.json`, or installed copies are not updated.
- The S-6 eval harness and its run records (about 1,800 files) stay on the branch `experimental/s6-evaluation`.
  Do not merge that branch into main, and do not delete it (the docs link to it): bring a finished result over
  as a small pull request from main with only the product files.
- Errors the user can fix raise `eqk.util.UsageError` (exit 4); never `raise RuntimeError(`, which
  would make an eqk bug look like a usage error (a test enforces this).
- Test: `python -m unittest -v tests.test_unit tests.test_acceptance tests.test_eqk_guard` (needs ruff,
  pytest, mypy, tsc, npm, markdownlint-cli2 on PATH; missing ones skip).
- Self-check: `python -m eqk verify --profile python-data --out /tmp/eqk-self .`
- After changing behaviour, regenerate evidence: `python scripts/poc_evidence.py`, and
  update `docs/POC_REPORT.md` with what changed.
- **Python support policy.** eqk supports every CPython version that is still maintained
  upstream (see devguide.python.org/versions). When a version reaches end of life, the next
  eqk release drops it: raise `requires-python`, the `__main__` check, ruff `target-version`
  and the CI matrix together. CI always tests the oldest supported version, the owner's
  reference version (currently 3.13), and the newest released version.
