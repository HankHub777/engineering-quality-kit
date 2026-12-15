"""What did the model receive at the start? Compare the first API request of two runs (stdlib only).

Usage:
    python context.py show REQUEST.json                 the skill listing entry, gitStatus, environment
    python context.py diff REQUEST_A.json REQUEST_B.json   unified diff of everything the model reads
                                                           (system blocks and messages; tool schemas
                                                           compared by name and hash only)

REQUEST.json is a body saved by capture_proxy.py (records/<batch>/<token>/requests/001-v1_messages.json).
Output is redacted like export.py (paths, user name, e-mail, the git user name), so it can be committed.
The raw request bodies hold the CLI's whole system prompt and the account's e-mail: do not commit them.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import sys
from pathlib import Path


def redact(text: str) -> str:
    text = re.sub(r"/(?:Users|home)/[^/\s]+/\.cache/eqk-s6-evals/work/[0-9a-f]{12}", "<run>", text)
    text = re.sub(r"/(?:Users|home)/[^/\s]+/\.cache/eqk-s6-evals", "<evals>", text)
    text = text.replace(os.path.expanduser("~"), "~")
    user = os.environ.get("USER", "")
    if user:
        text = re.sub(rf"\b{re.escape(user)}\b", "<user>", text)
    text = re.sub(
        r"[A-Za-z0-9._%+\-]+@(?!example\.invalid|anthropic\.com)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", "<email>", text
    )
    text = re.sub(r"(?m)^(Git user: ).+$", r"\1<git user>", text)
    text = re.sub(r"/(?:private/)?tmp/claude-\d+/[^\s\"',]*", "<tmp>", text)
    return text


def lines_of(req: dict) -> list[str]:
    out = []
    for i, b in enumerate(req.get("system") or []):
        out.append(f"=== system[{i}]")
        out += (b.get("text") or "").splitlines()
    for j, m in enumerate(req.get("messages") or []):
        content = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        for k, c in enumerate(content):
            out.append(f"=== messages[{j}].{m['role']}[{k}] ({c.get('type')})")
            out += (c.get("text") or json.dumps(c, ensure_ascii=False)).splitlines()
    out.append("=== tools (name, sha256 of the schema)")
    for t in req.get("tools") or []:
        out.append(f"{t.get('name')} {hashlib.sha256(json.dumps(t, sort_keys=True).encode()).hexdigest()[:12]}")
    out.append(f"=== model {req.get('model')}")
    return [redact(x) for x in out]


def section(lines: list[str], start: str, stop_prefixes: tuple[str, ...]) -> list[str]:
    for i, x in enumerate(lines):
        if x.startswith(start):
            out = [x]
            for y in lines[i + 1 :]:
                if y.startswith(stop_prefixes):
                    break
                out.append(y)
            return out
    return []


def main() -> int:
    cmd, *paths = sys.argv[1:]
    reqs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in paths]
    if cmd == "diff":
        a, b = lines_of(reqs[0]), lines_of(reqs[1])
        diff = list(difflib.unified_diff(a, b, "A", "B", n=1, lineterm=""))
        print("\n".join(diff) if diff else "(identical)")
        return 0
    lines = lines_of(reqs[0])
    print("\n".join(section(lines, "# gitStatus", ("Claude Code attached",))))
    print()
    print("\n".join(section(lines, "You have been invoked in the following environment", ("You are powered by",))))
    print()
    print("\n".join(x for x in lines if "quality-adoption:" in x))
    return 0


if __name__ == "__main__":
    sys.exit(main())
