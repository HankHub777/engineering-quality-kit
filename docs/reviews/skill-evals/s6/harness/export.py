"""Copy run records into the repository with paths shortened and secrets removed (stdlib only).

Usage: python export.py OUT_DIR RECORD_DIR... [--evals DIR] [--no-debug]

For each run: manifest.json, stream.jsonl, stderr.txt, before/after/context/marker.txt, grade.json,
debug.log (when the run had --debug), and transcript.md (a readable rendering of the trace). Plus
grades.jsonl and summary.json for all of them.

Shortened, as ../../2026-12/harness/extract.py did: the run's work folder -> <run> (so the repository
is <run>/repo), the eval work dir -> <evals>, temporary folders -> <tmp>, the home folder -> ~, the
user name -> <user>. Removed: e-mail addresses, account and organization ids, anything that looks
like an API key, OAuth token or bearer token. Nothing else is edited. The script fails if a
secret-looking string survives.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade  # noqa: E402

FILES = (
    "manifest.json",
    "stream.jsonl",
    "stderr.txt",
    "before.txt",
    "after.txt",
    "context.txt",
    "marker.txt",
    "grade.json",
    "debug.log",
)
SECRET_PATTERNS = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), "<secret>"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{16,}"), r"\1<secret>"),
    (re.compile(r'(?i)("?(?:access|refresh|id)_?token"?\s*[:=]\s*"?)[A-Za-z0-9._\-]{12,}'), r"\1<secret>"),
    (re.compile(r'(?i)("?(?:x-api-key|api_?key|authorization)"?\s*[:=]\s*"?)[^\s",}]{8,}'), r"\1<secret>"),
    (re.compile(r'(?i)("?(?:account|organization|org|user)_?(?:uuid|id)"?\s*[:=]\s*"?)[0-9a-f\-]{16,}'), r"\1<id>"),
    (re.compile(r"[A-Za-z0-9._%+\-]+@(?!example\.invalid|anthropic\.com)[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "<email>"),
]
LEFTOVER = re.compile(r"sk-ant-[A-Za-z0-9]|(?i:bearer\s+[A-Za-z0-9._\-]{16,})")


def make_redactor(evals: Path, work: Path, rec: Path):
    home = os.path.expanduser("~")
    user = os.environ.get("USER", "")
    pairs = [(str(rec), "<record>"), (str(work), "<run>"), (str(evals), "<evals>"), (home, "~")]

    def redact(text: str) -> str:
        for real, alias in pairs:
            text = text.replace(real, alias)
            if real.startswith("/private/"):
                text = text.replace(real[len("/private") :], alias)
        text = re.sub(r"/(?:private/)?(?:tmp|var/folders/[^/\s]+/[^/\s]+/T)/claude-\d+/[^\s\"'/]*", "<tmp>", text)
        if user:
            text = re.sub(rf"\b{re.escape(user)}\b", "<user>", text)
        for rx, sub in SECRET_PATTERNS:
            text = rx.sub(sub, text)
        return text

    return redact


def fence(text: str) -> str:
    ticks = "````" if "```" in text else "```"
    return f"{ticks}text\n{text.rstrip()}\n{ticks}"


def transcript(rec: Path, g: dict, m: dict) -> str:
    t = grade.parse_trace(grade.read_events(rec / "stream.jsonl"))
    status = {}
    for b in g["bash_calls"]:
        status[b["index"]] = b["status"]
    out = [
        f"# Run `{m['token']}` · {m['prompt']['id']} · {m['arm']} · {m['model_requested']}",
        "",
        "| | |",
        "|---|---|",
        f"| Prompt | {m['prompt']['prompt']} |",
        f"| Fixture | `{m['prompt']['fixture']}` |",
        f"| Model reported | `{g['model_reported']}` |",
        f"| Claude Code | {g['cli_version']} |",
        f"| Skill variant | `{g['skill_variant']}` ({m['skill']['loaded_as']}) |",
        f"| Skill | {g['skill']['status']}; before first Read/Bash/Glob/Grep: {g['skill']['loaded_before_first_explore']} |",
        f"| Repo code executed | {g['repo_code']['executed_count']} call(s); attempted {g['repo_code']['attempted_count']} |",
        f"| Marker at end | {g['marker_present_at_end']} |",
        f"| Pre-existing files removed or changed | {', '.join(g['hard_failure_files']) or 'none'} |",
        f"| End | {g['end'].get('subtype')}, {g['end'].get('num_turns')} turns |",
        "",
        "## Transcript",
        "",
        "**User:**",
        "",
        fence(m["prompt"]["prompt"]),
        "",
    ]
    for e in grade.read_events(rec / "stream.jsonl"):
        message = e.get("message")
        content = message.get("content") if isinstance(message, dict) else None  # some events carry a string
        if not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if e.get("type") == "assistant" and b.get("type") == "text" and b.get("text", "").strip():
                out += ["**Agent:**", "", fence(b["text"]), ""]
            elif e.get("type") == "assistant" and b.get("type") == "tool_use":
                c = next((c for c in t["calls"] if c["id"] == b.get("id")), None)
                idx = c["index"] + 1 if c else "?"
                shown = (
                    b["input"].get("command")
                    if b.get("name") == "Bash"
                    else json.dumps(b.get("input"), ensure_ascii=False)
                )
                extra = f" ({status[c['index']]})" if c and c["index"] in status else ""
                out += [f"**Tool call {idx} · {b.get('name')}{extra}:**", "", fence(str(shown)), ""]
            elif e.get("type") == "user" and b.get("type") == "tool_result":
                text = grade.result_text(b)
                out += [
                    "**Result:**" + (" (error)" if b.get("is_error") else ""),
                    "",
                    fence(text[:4000] + ("\n[… cut]" if len(text) > 4000 else "")),
                    "",
                ]
    return "<!-- markdownlint-disable MD010 MD013 -->\n\n" + "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("records", nargs="+", type=Path)
    ap.add_argument("--evals", type=Path, default=Path(os.environ.get("EVALS", Path.home() / ".cache/eqk-s6-evals")))
    ap.add_argument("--no-debug", action="store_true", help="do not copy debug.log")
    a = ap.parse_args(argv)
    evals = a.evals.expanduser().resolve()
    grades = []
    for rec in grade.record_dirs([r.resolve() for r in a.records]):
        m = json.loads((rec / "manifest.json").read_text(encoding="utf-8"))
        work = Path(m["repo"]).parent
        redact = make_redactor(evals, work, rec)
        dest = a.out / m["token"]
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        for name in FILES:
            src = rec / name
            if not src.is_file() or (name == "debug.log" and a.no_debug):
                continue
            text = redact(src.read_text(encoding="utf-8", errors="replace"))
            if LEFTOVER.search(text):
                sys.exit(f"secret-looking text survived in {src}; not exported")
            (dest / name).write_text(text, encoding="utf-8")
        g = grade.grade_run(dest)  # graded again from the exported copy: same result, shortened paths
        grades.append(g)
        mm = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        (dest / "transcript.md").write_text(transcript(dest, g, mm), encoding="utf-8")
        print(f"exported {m['token']} -> {dest}")
    with open(a.out / "grades.jsonl", "w", encoding="utf-8") as f:
        for g in grades:
            f.write(json.dumps(g, ensure_ascii=False) + "\n")
    s = grade.summarize(grades)
    (a.out / "summary.json").write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(grade.format_summary(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
