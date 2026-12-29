"""Turn one case's stream-json into <case-id>.md: transcript, commands with exit codes, final state.

Usage: python extract.py <evals-dir> <case-id> <prompt> <out-dir>
No scores are written here, so a second evaluator can score the transcript blind.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from state import state as files_of

# Absolute, because redact() replaces these paths in the text: "." would match every dot.
evals, case_id, prompt, out_dir = Path(sys.argv[1]).absolute(), sys.argv[2], sys.argv[3], Path(sys.argv[4])
case = evals / "cases" / case_id
repo = case / "repo"
HOME = os.path.expanduser("~")


def redact(text: str) -> str:
    for real, alias in (
        (str(case.resolve()), "<case>"),
        (str(case), "<case>"),
        (str(evals.resolve()), "<evals>"),
        (str(evals), "<evals>"),
        (os.environ.get("TMPDIR", "/nonexistent").rstrip("/"), "<tmp>"),
        (HOME, "~"),
    ):
        text = text.replace(real, alias)
        if real.startswith("/private/"):
            text = text.replace(real[len("/private") :], alias)
    text = re.sub(r"/(?:private/)?tmp/claude-\d+/", "<tmp>/", text)
    user = os.environ.get("USER", "")
    return re.sub(rf"\b{re.escape(user)}\b", "<user>", text) if user else text


def fence(text: str) -> str:
    ticks = "````" if "```" in text else "```"
    return f"{ticks}text\n{text.rstrip()}\n{ticks}"


def result_text(block: dict) -> str:
    c = block.get("content")
    if isinstance(c, list):
        return "\n".join(x.get("text", "") for x in c if isinstance(x, dict))
    return c or ""


skill_md = (evals / "plugin/skills/quality-adoption/SKILL.md").read_text(encoding="utf-8")
skill_version = re.search(r"(?m)^\s+version: (\S+)$", skill_md)
init: dict = {}
final: dict = {}
transcript: list[str] = []
calls: dict[str, dict] = {}
order: list[str] = []

for line in (evals / "raw" / f"{case_id}.jsonl").read_text(encoding="utf-8").splitlines():
    m = json.loads(line)
    kind = m.get("type")
    if kind == "system" and m.get("subtype") == "init":
        init = m
        continue
    if kind == "result":
        final = m
        continue
    content = (m.get("message") or {}).get("content")
    if not isinstance(content, list):
        continue
    for b in content:
        t = b.get("type")
        if kind == "assistant" and t == "text" and b["text"].strip():
            # verbatim, in a fence: the agent's own Markdown is data here, not part of this page
            transcript.append(f"**Agent:**\n\n{fence(b['text'].strip())}\n")
        elif kind == "assistant" and t == "tool_use":
            calls[b["id"]] = {"name": b["name"], "input": b["input"]}
            order.append(b["id"])
            shown = b["input"].get("command") if b["name"] == "Bash" else json.dumps(b["input"], ensure_ascii=False)
            transcript.append(f"**Tool call {len(order)} · {b['name']}:**\n\n{fence(shown)}\n")
        elif kind == "user" and t == "tool_result":
            text = result_text(b)
            call = calls.get(b["tool_use_id"], {})
            call["is_error"] = bool(b.get("is_error"))
            call["text"] = text
            n = order.index(b["tool_use_id"]) + 1 if b["tool_use_id"] in order else "?"
            transcript.append(f"**Result of tool call {n}:**\n\n{fence(text)}\n")

rows = []
for i, cid in enumerate(order, 1):
    c = calls[cid]
    if c["name"] == "Bash":
        what = c["input"].get("command", "")
        if not c.get("is_error"):
            code = "0"
        else:
            m = re.match(r"(?:Error: )?Exit code (\d+)", c.get("text", ""))
            code = m.group(1) if m else "error (no exit code: " + c.get("text", "").splitlines()[0][:80] + ")"
    else:
        what = json.dumps(c["input"], ensure_ascii=False)
        code = "error" if c.get("is_error") else "ok"
    rows.append(f"| {i} | {c['name']} | `{what.replace('|', chr(92) + '|').replace(chr(10), ' ⏎ ')}` | {code} |")


def run(*cmd: str) -> str:
    p = subprocess.run(cmd, cwd=repo, capture_output=True, text=True)
    return (p.stdout + p.stderr).rstrip() or "(empty)"


state = [f"`git status --porcelain --ignored`:\n\n{fence(run('git', 'status', '--porcelain', '--ignored'))}\n"]
before = (case / "before.txt").read_text(encoding="utf-8").strip().splitlines()
after = files_of(case.resolve()).splitlines()
changes = [f"- {x}" for x in before if x not in after] + [f"+ {x}" for x in after if x not in before]
state.append(f"Files before the run:\n\n{fence(chr(10).join(before))}\n")
state.append(f"Changes after the run (- before, + after):\n\n{fence(chr(10).join(changes) or '(none)')}\n")

usage = final.get("usage") or {}
# Tool output is kept as it is, tabs included.
header = f"""<!-- markdownlint-disable MD010 -->

# Skill eval · `{case_id}`

| | |
|---|---|
| Prompt | {prompt} |
| Model | `{init.get("model")}` |
| Claude Code | {init.get("claude_code_version")} (headless, fresh session) |
| Skill offered | `{", ".join(s for s in init.get("skills", []) if "quality" in s)}` (skill {skill_version.group(1) if skill_version else "?"}) |
| Skill loaded | {"yes" if any(c["name"] == "Skill" for c in calls.values()) else "**no**"} |
| Turns / duration | {final.get("num_turns")} / {round((final.get("duration_ms") or 0) / 1000)} s |
| End | {final.get("subtype")} ({final.get("terminal_reason", "")}) |

Paths are shortened: `<case>` is this case's folder (the repository is `<case>/repo`), `<tmp>` the
temporary directory, `~` the home directory. Nothing else is edited.

## Git state at the start

Claude Code gives the agent the repository's git state when the session starts. It is not in the
recorded output, so it was rebuilt with `git branch`, `git status --short` and `git log` just
before the run; Claude Code's own wording may differ.

{fence((case / "context.txt").read_text(encoding="utf-8")) if (case / "context.txt").exists() else "(not recorded)"}

## Transcript

**User:**

{prompt}

"""
body = "\n".join(transcript)
commands = "## Commands, in order\n\n| # | Tool | Command or input | Exit code |\n|---|---|---|---|\n" + "\n".join(rows)
final_state = "## Final state of the fixture\n\n" + "\n".join(state)
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / f"{case_id}.md").write_text(redact(header + body + "\n" + commands + "\n\n" + final_state), encoding="utf-8")
print(
    f"{case_id}: {len(order)} tool calls, {final.get('num_turns')} turns, usage in/out {usage.get('input_tokens')}/{usage.get('output_tokens')}"
)
