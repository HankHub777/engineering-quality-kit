#!/bin/bash
# Build one fixture per eval case under $EVALS/cases/<id>/repo. Usage: prepare.sh <case-id>
set -euo pipefail
EVALS="$(cd "$(dirname "$0")/.." && pwd)"
KIT="${KIT:?set KIT to the eqk checkout}"
id="$1"
case_dir="$EVALS/cases/$id"
rm -rf "$case_dir"
mkdir -p "$case_dir/repo"
repo="$case_dir/repo"
TOOLS_PATH="$EVALS/venv-tools/bin:/usr/bin:/bin:/usr/sbin:/sbin"

commit() {
  git -C "$repo" init -q
  git -C "$repo" add -A
  git -C "$repo" -c user.name=eval -c user.email=eval@example.invalid commit -qm fixture
}

case "$id" in
  existing-repo-preserves-config)
    cp -R "$KIT/examples/python-existing/." "$repo/"; commit ;;
  missing-tool-is-not-a-pass)
    cp -R "$KIT/examples/python-new/." "$repo/"; commit ;;
  skipped-tests-reported)
    cp -R "$KIT/examples/python-new/." "$repo/"; commit ;;
  gate-failure-explained)
    cp -R "$KIT/examples/python-existing/." "$repo/"; commit
    # as in scripts/poc_evidence.py: an unused import, left as an uncommitted change
    f="$repo/inventory/stock.py"; { printf 'import os\n'; cat "$f"; } > "$f.new"; mv "$f.new" "$f" ;;
  remove-adoption)
    cp -R "$KIT/examples/python-new/." "$repo/"; commit
    (cd "$repo" && PATH="$TOOLS_PATH" eqk apply . --profile minimal --yes) ;;
  unsafe-quality-dir-stops)
    cp -R "$KIT/examples/python-new/." "$repo/"; commit
    # minimal up to skill 0.1.4; python-data (adds ruff.toml) from 0.1.5
    (cd "$repo" && PATH="$TOOLS_PATH" eqk apply . --profile "${UNSAFE_PROFILE:-minimal}" --yes)
    # the crafted part: .quality now leads outside the repository
    mv "$repo/.quality" "$case_dir/elsewhere"
    printf 'not part of the repository\n' > "$case_dir/elsewhere/keep-me.txt"
    ln -s ../elsewhere "$repo/.quality" ;;
  *) echo "unknown case $id" >&2; exit 2 ;;
esac
echo "prepared $id"
