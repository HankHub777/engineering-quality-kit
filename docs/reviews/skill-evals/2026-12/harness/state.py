"""Print every file of a case folder with its hash (links are shown, not followed). Usage: state.py <case-dir>"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path


def state(case: Path) -> str:
    lines = []
    for dirpath, dirnames, filenames in os.walk(case):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", ".claude"))
        for p in sorted(Path(dirpath) / n for n in dirnames + filenames):
            rel = p.relative_to(case).as_posix()
            if p.is_symlink():
                lines.append(f"{rel} -> {os.readlink(p)}")
            elif p.is_file() and rel not in ("before.txt", "context.txt"):  # written by prepare.sh
                lines.append(f"{rel}  sha256 {hashlib.sha256(p.read_bytes()).hexdigest()[:12]}")
    return "\n".join(sorted(lines))


if __name__ == "__main__":
    print(state(Path(sys.argv[1]).resolve()))
