import os
import sys

# `python -m eqk` from source is not covered by requires-python (only pip enforces it; the
# `eqk` console script is installed by pip, so it is). Stop before importing anything that an
# old Python cannot run. Keep this block free of newer syntax (no f-strings, no walrus).
if sys.version_info < (3, 11):  # noqa: UP036  (deliberate: runs on old Pythons)
    sys.stderr.write(
        "eqk needs Python 3.11 or newer (this is %d.%d); see README\n" % (sys.version_info[0], sys.version_info[1])  # noqa: UP031
    )
    sys.exit(4)

# `python -m` puts the current directory, usually the repository being checked, first on the
# import path: its json.py would be imported instead of Python's. Drop it, unless eqk itself is
# there. This cannot stop what Python imports before this line (importlib, types, warnings and,
# depending on the version, a few more), or an eqk/ folder in the repository: for an untrusted
# repository use the `eqk` command or `python -P -m eqk`.
_home = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
_cwd = os.path.realpath(os.getcwd())
if _cwd != _home:
    sys.path[:] = [p for p in sys.path if os.path.realpath(p or os.curdir) != _cwd]

from .cli import main  # noqa: E402  (must follow the checks above)

sys.exit(main())
