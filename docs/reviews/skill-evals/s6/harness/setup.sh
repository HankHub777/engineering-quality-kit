#!/bin/bash
# Build the tool venv the agent gets on its PATH: eqk from a given checkout, plus the tool versions
# in docs/poc-evidence/environment.txt (ruff 0.17.4, pytest 9.2.0, mypy 2.4.1).
#
# Usage: KIT=/path/to/eqk-checkout EVALS=/path/to/workdir [PYTHON=python3.12] setup.sh
# Writes $EVALS/venv-tools/ and $EVALS/venv-tools.json (eqk version, source commit, pip freeze).
# eqk is installed as a copy (not editable), so later changes to the checkout do not leak into runs.
set -euo pipefail
KIT="${KIT:?set KIT to the eqk checkout}"
EVALS="${EVALS:-$HOME/.cache/eqk-s6-evals}"
PYTHON="${PYTHON:-python3}"
mkdir -p "$EVALS"
rm -rf "$EVALS/venv-tools"
"$PYTHON" -m venv "$EVALS/venv-tools"
pip="$EVALS/venv-tools/bin/python -m pip --disable-pip-version-check -q"
$pip install "$KIT" ruff==0.17.4 pytest==9.2.0 mypy==2.4.1
commit="$(git -C "$KIT" rev-parse HEAD)"
dirty="$(git -C "$KIT" status --porcelain --untracked-files=no | wc -l | tr -d ' ')"
"$EVALS/venv-tools/bin/python" - "$commit" "$dirty" "$KIT" > "$EVALS/venv-tools.json" <<'EOF'
import json, subprocess, sys
venv = sys.prefix + "/bin/"
def out(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()
print(json.dumps({
    "eqk_version": out(venv + "eqk", "--version"),
    "eqk_source_commit": sys.argv[1],
    "eqk_source_tracked_changes": int(sys.argv[2]),
    "python": sys.version.split()[0],
    "tools": {t: out(venv + t, "--version").splitlines()[0] for t in ("ruff", "pytest", "mypy")},
    "pip_freeze": out(sys.executable, "-m", "pip", "freeze", "--disable-pip-version-check").splitlines(),
}, indent=2))
EOF
cat "$EVALS/venv-tools.json"
