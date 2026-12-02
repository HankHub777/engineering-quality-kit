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
