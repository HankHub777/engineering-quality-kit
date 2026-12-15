"""Print every file under a folder with its hash (links are shown, not followed).

Usage: state.py <dir>      one line per file: "<rel>  sha256 <hex12>" or "<rel> -> <target>"
       state.py --tree-hash <dir>   sha256 of that listing plus the git HEAD, for the manifest

Copied from ../../2026-12/harness/state.py and changed: it lists a repository (not a case folder)
and skips `.git` and `.claude` (the CLI creates `.claude/.cc-writes/` in every run).
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = (".git", ".claude")


def state(root: Path) -> str:
    lines = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for p in sorted(Path(dirpath) / n for n in dirnames + filenames):
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                lines.append(f"{rel} -> {os.readlink(p)}")
            elif p.is_file():
                lines.append(f"{rel}  sha256 {hashlib.sha256(p.read_bytes()).hexdigest()[:12]}")
    return "\n".join(sorted(lines))


def tree_hash(root: Path) -> str:
    head = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return hashlib.sha256((state(root) + "\nHEAD " + head).encode()).hexdigest()


if __name__ == "__main__":
    if sys.argv[1] == "--tree-hash":
        print(tree_hash(Path(sys.argv[2]).resolve()))
    else:
        print(state(Path(sys.argv[1]).resolve()))
