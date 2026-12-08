#!/bin/bash
# Run one eval case in a fresh, headless Claude Code session. Usage: run.sh <case-id> <prompt>
set -uo pipefail
EVALS="$(cd "$(dirname "$0")/.." && pwd)"
CLAUDE="${CLAUDE:?set CLAUDE to the claude CLI binary}"
id="$1"; prompt="$2"
bin="$EVALS/venv-tools/bin"
[ "$id" = missing-tool-is-not-a-pass ] && bin="$EVALS/venv-eqk-only/bin"
cd "$EVALS/cases/$id/repo"
# env -i: nothing from the evaluating session (its variables, auth, effort) reaches the agent.
env -i HOME="$HOME" USER="$USER" LOGNAME="$USER" SHELL=/bin/zsh TERM=xterm-256color \
  LANG=en_US.UTF-8 TMPDIR="$TMPDIR" PATH="$bin:/usr/bin:/bin:/usr/sbin:/sbin" \
  "$CLAUDE" -p "$prompt" \
    --output-format stream-json --verbose \
    --setting-sources project,local \
    --no-session-persistence \
    --plugin-dir "$EVALS/plugin" \
    --allowedTools Bash Read Glob Grep \
    --settings '{"sandbox":{"enabled":true,"autoAllowBashIfSandboxed":true}}' \
    < /dev/null > "$EVALS/raw/$id.jsonl" 2> "$EVALS/raw/$id.stderr"
status=$?
echo "$id: claude exit $status"
exit "$status"
