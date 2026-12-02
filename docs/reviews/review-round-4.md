# eqk review round 4

| Step | What | Branch / PR | State |
|---|---|---|---|
| 1 | Python version policy and CI matrix | `chore/python-policy`, PR #6 | merged `0e581ff` |
| 2 | G-1, G-2, R-11, F-1, F-2 | `fix/review-round-4`, PR #7 | open |
| 3 | Windows round | `fix/windows` | not started |
| 4 | Skill eval cases | `docs/skill-evals` | not started |

## Step 1 — Python version policy and CI matrix

### Step 1: per-item results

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

### Step 1: where the evidence differed from the work list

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

### Step 1: appendix — current code of the main change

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

## Step 2 — correctness and safety

### Step 2: per-item results

| ID | Reproduced? | Commit | Test |
|---|---|---|---|
| G-2 | **yes**, all Windows jobs; also macOS | `484647b` (tests), `e3b09bb` (fix) | `PlantedExecutables` (2) |
| G-1 | yes | `848fdde` | `NonUtf8Console.test_verify_json_is_lossless_on_cp1252_stdout` |
| R-11 | by test (2 of 3 failed before) | `496618d` | `AtomicReports` (3) |
| F-1 | yes | `1b78b91` | `ApplyPartialFailure` (+3), one `failed` case in `test_invalid_manifest_exits_4` |
| F-2 | not needed (decided) | `3ebf2db` | existing R-6 guard test |

Suite: 72 → 81 tests. The report schema, `inspect --json` and `plan --json` fields are
unchanged; only the internal manifest gained `"failed"`.

**G-2 before the fix** (run 46831927442, tests pushed alone; identical on Windows 3.11, 3.13
and 3.15), current directory = the repo:

| Planted file | Result before | After |
|---|---|---|
| `git.exe` (a copy of `whoami.exe`) | `inspect` ran it: `is_repo: False` | real git: `is_repo: True` |
| `ruff.exe` | chosen: `.\ruff.EXE`, source `PATH` | the `ruff` on `PATH`, absolute path |
| `ruff.exe`, with an empty `.venv` | chosen, source **`repo-venv`** | the `ruff` on `PATH` |
| macOS: `git` / `ruff` scripts, `PATH` with an empty entry | same: planted files run / chosen | real ones |

**G-1**: `error: 中文訊息 ✗` arrived as `error: ???? ?`; now identical after `json.loads`.

**F-1**: a denied exclusive create gave exit 5, then "already applied". Now exit 4 "could not
create .quality/eqk.json: …; run `eqk revert` to clean up", then "a previous apply failed
partway"; revert restores the tree.

### Step 2: where the evidence differed from the work list

- **G-2**: macOS is affected too. An empty entry in `PATH` (a leading, trailing or double `:`)
  means the current directory on POSIX. eqk now ignores empty entries. The cause in
  `resolve_tool` is wider than described: `shutil.which` on Windows searches the current
  directory first even when given `path=`, so the repo-local lookups were affected as well.
- **G-1**: the test uses node instead of pytest. pytest inherits `PYTHONIOENCODING=cp1252` and
  escapes the Chinese text itself, before eqk sees it (that is W-6). Node always writes UTF-8.
- **R-11**: the temp file is opened with `open(…, "x")`, not `tempfile`, which would have made
  the reports readable by their owner only.
- **F-1**: in a read-only repository the manifest cannot be written either, so "run `eqk
  revert`" would be wrong. apply then says "nothing was created" (or lists files to remove by
  hand) and exits 4. Two older tests expected the raw `OSError` and now expect `UsageError`.

### Open findings (not fixed, both reproduced on macOS)

- **G-5** (medium): `eqk inspect` runs the command in a repo's `.git/config` `core.fsmonitor`,
  because `git status` does. Reproduced: a marker file was created by the configured script.
  `git clone` does not copy `.git/config`; an unpacked archive or shared folder can contain
  one. Likely fix: `git -c core.fsmonitor=false …`; `git status` can also run filter drivers
  (`filter.*.clean`) from the same file, which needs its own check.
- **G-6** (medium): `python -m eqk inspect .` inside a repo containing `json.py` executed that
  file. Python adds the current directory to the import path for `-m`. The installed `eqk`
  command and `python -P -m eqk` did not. eqk's own code starts too late to prevent it, so the
  fix is in how it is started: README and SKILL.md could recommend the installed command or
  `python -P -m eqk`.

### Questions for the owner

1. Fix G-5 and G-6 before the Windows round, or in it? Both matter for OpenDev Lens ("open a
   repo" must not run its code).
2. If a reader keeps a report open for longer than the 0.5 s of retries on Windows, `verify`
   fails with exit 5. Should that become exit 4 with an explanation? It fits W-5.

### Step 2: appendix — current code of the main changes

`eqk/util.py` (G-2):

```python
def _find_in(name: str, dirs: list[str]) -> str | None:
    """Absolute path of program `name` in one of `dirs`, and nowhere else.

    eqk is run inside repositories it does not trust. shutil.which (even with path=) and
    CreateProcess on Windows look in the current directory first, and an empty PATH entry means
    the current directory on POSIX: a repo could plant its own `git`. So: no bare names, and
    the current directory counts only if it is literally listed.
    """
    names = [name]
    if sys.platform == "win32":
        exts = [e for e in (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep) if e]
        names = [name + e for e in exts]
        if name.lower().endswith(tuple(e.lower() for e in exts)):
            names.insert(0, name)
    for d in dirs:
        for n in names if d else ():
            full = os.path.abspath(os.path.join(d, n))
            if os.path.isfile(full) and os.access(full, os.X_OK):
                return full
    return None


def _path_dirs() -> list[str]:
    default = "" if sys.platform == "win32" else os.defpath  # the Windows default contains "."
    return os.environ.get("PATH", default).split(os.pathsep)


@lru_cache(maxsize=1)
def _git_exe() -> str | None:
    return _find_in("git", _path_dirs())
```

`eqk/verify.py` (R-11):

```python
def _write_atomic(path: Path, text: str) -> None:
    """Write next to `path`, then rename over it: a reader sees the old file or the whole new one."""
    tmp = path.with_name(f".{path.name}.{secrets.token_hex(4)}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as fh:
            fh.write(text)
        for attempt in range(6):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: a reader has the target open
                if attempt == 5:
                    raise
                time.sleep(0.1)
    finally:
        tmp.unlink(missing_ok=True)  # already renamed on success
```

`eqk/adoption.py`, the end of `apply` (F-1):

```python
    except OSError as e:  # permissions, disk full: the user can fix it
        manifest["failed"] = True
        raise UsageError(f"could not create {a['path']}: {e}; run `eqk revert` to clean up") from e
    except BaseException:
        manifest["failed"] = True
        raise
    finally:
        # Written even if creation fails midway, so every file already created stays revertible.
        try:
            (root / MANIFEST).parent.mkdir(parents=True, exist_ok=True)
            (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        except OSError as e:  # e.g. a read-only repository: there is nothing for revert to use
            left = ", ".join(c["path"] for c in created)
            state = f"remove these files by hand: {left}" if left else "nothing was created"
            raise UsageError(f"could not write {MANIFEST}: {e}; {state}") from e
```
