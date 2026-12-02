# eqk review round 4

| Step | What | Branch / PR | State |
|---|---|---|---|
| 1 | Python version policy and CI matrix | `chore/python-policy`, PR #6 | open, CI green |
| 2 | G-1, G-2, R-11, F-1, F-2 | `fix/review-round-4` | not started |
| 3 | Windows round | `fix/windows` | not started |
| 4 | Skill eval cases | `docs/skill-evals` | not started |

## Step 1 — Python version policy and CI matrix

### Per-item results

| ID | Commit | Result |
|---|---|---|
| P-1 | `465ca33`, `f5c5cac` (style) | `requires-python >= 3.11`, ruff `py311`; fallback parser, version branch and "not validated" warning removed, with the one test that covered only the fallback |
| P-2 | `3efeecb` | `python -m eqk` on Python < 3.11 exits 4 with a message; `UnsupportedPython` (2 tests) |
| P-3 | `be724d1` | support policy in `AGENTS.md` |
| P-4 | `06dbaed` | macOS and Windows × 3.11 / 3.13 / 3.15, six full jobs; Linux return conditions |
| P-5 | `54dd6d3` | README requirements and install |
| G-4 | `14d526b` | recorded as a known limitation, no change |

Evidence:

- CI at `14d526b` (run 46817094774): all six jobs pass. 72 tests each; 0 skipped on macOS,
  5 skipped on Windows (all "needs POSIX …"). Patch versions: 3.11.9, 3.13.17, 3.15.2.
- Locally (macOS arm64, Python 3.12.10): 72 tests OK, 0 skipped; every other check clean.
- P-2 before the fix: with a faked `sys.version_info` of 3.10, `--version` exited 0. After:
  exit 4. On macOS's real Python 3.9.6: `eqk needs Python 3.11 or newer (this is 3.9); see
  README`, exit 4.
- Test count: 71 → 72 (one fallback test removed, two P-2 tests added).

### Where the evidence differed from the work list

- **P-2**: overriding `sys.version_info` works. The test passes `--version`, because eqk
  without arguments already exits 4 and the test would pass for the wrong reason.
- **P-2**: ruff flags the check as outdated (`UP036`) and its `%` formatting (`UP031`). Both
  are deliberate, so the lines carry `noqa`.
- **P-4**: no per-job tool versions were needed; every pin installs and runs on 3.11 and 3.15.

- **Evidence script**: the self-check covers the whole folder, untracked files included, and
  `ruff format` also checks Python blocks in Markdown. A first run in the working folder
  showed `WARN py.format` because of an untracked local note. The committed evidence comes
  from a clean clone of the branch.

### Open findings and questions

- `scripts/poc_evidence.sh` should run the self-check on tracked files only (for example, in a
  clean clone). Suggested for W-8, which ports the script to Python.
- Not tested: the `pipx` and `uv tool` commands themselves (neither is installed here).
  `pip install .` into a fresh venv gave a working `eqk` command.
- Owner action: the six jobs (`macos-latest / py3.11`, `py3.13`, `py3.15` and the same for
  `windows-latest`) can now be made required status checks.

### Appendix — current code of the main change

`eqk/__main__.py`:

```python
import sys

# `python -m eqk` from source is not covered by requires-python (only pip enforces it; the
# `eqk` console script is installed by pip, so it is). Stop before importing anything that an
# old Python cannot run. Keep this block free of newer syntax (no f-strings, no walrus).
if sys.version_info < (3, 11):  # noqa: UP036  (deliberate: runs on old Pythons)
    sys.stderr.write(
        "eqk needs Python 3.11 or newer (this is %d.%d); see README\n" % (sys.version_info[0], sys.version_info[1])  # noqa: UP031
    )
    sys.exit(4)

from .cli import main  # noqa: E402  (must follow the version check)

sys.exit(main())
```
