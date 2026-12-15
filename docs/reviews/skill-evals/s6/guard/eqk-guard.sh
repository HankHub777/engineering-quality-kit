#!/bin/sh
# Launcher for the eqk S-6 guard (a Claude Code PreToolUse hook; see README.md).
#
# Its job is to start eqk_guard.py with an interpreter the repository cannot have planted:
# - PATH is a fixed list of system folders; the inherited PATH is never searched (an activated
#   .venv, or a PATH entry inside the repository, would otherwise supply "python3").
# - Fixed folders inside the project (CLAUDE_PROJECT_DIR) or the hook's working folder are dropped.
# - python3 is refused when its real path lies inside the project or the working folder.
# - The guard runs with -I -S: no PYTHON* variables, no script folder, no site-packages.
#   Bytecode is cached under $CLAUDE_PLUGIN_DATA/pycache (see below).
#
# It fails open: whatever goes wrong, it exits 0 with no output (Claude Code then applies its
# normal permission flow) and appends one line to $CLAUDE_PLUGIN_DATA/eqk-guard.log when set.
# It never exits 2, which Claude Code would read as "block".

FIXED_PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"

EQK_GUARD_USER_PATH="${PATH:-}"   # data for the guard (where a bare name would resolve); never searched here
export EQK_GUARD_USER_PATH
PATH="$FIXED_PATH"
export PATH

log() {
    [ -n "${CLAUDE_PLUGIN_DATA:-}" ] || return 0
    /bin/mkdir -p "$CLAUDE_PLUGIN_DATA" 2>/dev/null
    printf '%s eqk-guard launcher: %s\n' "$(/bin/date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" \
        >> "$CLAUDE_PLUGIN_DATA/eqk-guard.log" 2>/dev/null
    return 0
}

realdir() { (CDPATH='' cd -P -- "$1" 2>/dev/null && pwd -P); }

# inside DIR ROOT: DIR is ROOT or below it. A root of "/" (or empty) never counts.
inside() {
    [ -n "$2" ] && [ "$2" != "/" ] || return 1
    case "$1/" in "$2"/*) return 0 ;; esac
    return 1
}

proj=""
[ -n "${CLAUDE_PROJECT_DIR:-}" ] && proj=$(realdir "$CLAUDE_PROJECT_DIR")
here_cwd=$(pwd -P 2>/dev/null)

safe=""
old_ifs=$IFS
IFS=:
for d in $FIXED_PATH; do
    IFS=$old_ifs
    r=$(realdir "$d") || continue
    if inside "$r" "$proj" || inside "$r" "$here_cwd"; then
        log "dropped PATH entry $d: inside the project or working folder"
        continue
    fi
    safe="${safe:+$safe:}$r"
done
IFS=$old_ifs
PATH="$safe"
export PATH

py=$(command -v python3 2>/dev/null)
if [ -z "$py" ]; then
    log "no python3 on the fixed PATH; guard not run"
    exit 0
fi
real=$(realpath "$py" 2>/dev/null || readlink -f "$py" 2>/dev/null)
if [ -z "$real" ]; then
    log "cannot resolve the real path of $py; guard not run"
    exit 0
fi
if inside "$real" "$proj" || inside "$real" "$here_cwd"; then
    log "refused $py (real path $real is inside the project or working folder); guard not run"
    exit 0
fi

case "$0" in */*) launcher_dir=${0%/*} ;; *) launcher_dir=. ;; esac
guard_dir=$(realdir "$launcher_dir")
guard="$guard_dir/eqk_guard.py"
if [ -z "$guard_dir" ] || [ ! -f "$guard" ]; then
    log "guard script not found next to the launcher; guard not run"
    exit 0
fi

# The stdlib of macOS's /usr/bin/python3 ships without .pyc files and its folder is read-only, so
# every start would compile json, re, shlex and subprocess again (~40 ms). Cache them in the
# plugin's own data folder instead (written only by the user's own processes).
set -- -I -S
cache="${CLAUDE_PLUGIN_DATA:-}"
if [ -n "$cache" ] && ! inside "$(realdir "$cache")" "$proj" && ! inside "$(realdir "$cache")" "$here_cwd"; then
    set -- "$@" -X "pycache_prefix=$cache/pycache"
fi
out=$("$py" "$@" "$guard")
rc=$?
if [ "$rc" -ne 0 ]; then
    log "guard exited $rc; no decision"
    exit 0
fi
[ -n "$out" ] && printf '%s\n' "$out"
exit 0
