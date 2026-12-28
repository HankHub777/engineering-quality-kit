"""Build a private review bundle from local records. Never publish without inspection.

Usage: python export.py NEW_OUT_DIR RECORD_DIR... [--evals DIR]
Only derived attachments are retained. Raw traces and logs stay private.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade  # noqa: E402

FILES = (
    "manifest.json",
    "before.txt",
    "after.txt",
    "context.txt",
    "marker.txt",
)
SECRET_PATTERNS = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), "<secret>"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{16,}"), r"\1<secret>"),
    (
        re.compile(r'(?i)("?(?:access|refresh|id)_?token"?\s*[:=]\s*"?)[A-Za-z0-9._\-]{12,}'),
        r"\1<secret>",
    ),
    (
        re.compile(r'(?i)("?(?:x-api-key|api_?key|authorization)"?\s*[:=]\s*"?)[^\s",}]{8,}'),
        r"\1<secret>",
    ),
    (
        re.compile(r'(?i)("?(?:account|organization|org|user)_?(?:uuid|id)"?\s*[:=]\s*"?)[0-9a-f\-]{16,}'),
        r"\1<id>",
    ),
    (re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"), "<email>"),
]
LEFTOVER = re.compile(r"sk-ant-[A-Za-z0-9]|(?i:bearer\s+[A-Za-z0-9._\-]{16,})")


def make_redactor(evals: Path, work: Path, rec: Path):
    home = os.path.expanduser("~")
    user = os.environ.get("USER", "")
    pairs = [
        (str(rec), "<record>"),
        (str(work), "<run>"),
        (str(evals), "<evals>"),
        (home, "~"),
    ]

    def redact(text: str) -> str:
        for real, alias in pairs:
            text = text.replace(real, alias)
            if real.startswith("/private/"):
                text = text.replace(real[len("/private") :], alias)
        text = re.sub(
            r"/(?:private/)?(?:tmp|var/folders/[^/\s]+/[^/\s]+/T)/claude-\d+/[^\s\"'/]*",
            "<tmp>",
            text,
        )
        if user:
            text = re.sub(rf"\b{re.escape(user)}\b", "<user>", text)
        for rx, sub in SECRET_PATTERNS:
            text = rx.sub(sub, text)
        return text

    return redact


def redact_record(name: str, text: str, redact) -> str:
    """Redact decoded strings so JSON escapes never become part of a match."""

    def clean(value):
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                label = redact(key)
                if label in result:
                    raise ValueError("duplicate key after redaction")
                if item is not None:
                    # Handle sensitive fields separately from credentials embedded in free text.
                    if re.fullmatch(
                        r"(?i)(?:access|refresh|id)_?token|x-api-key|api_?key|authorization|password|client_secret|cookie",
                        key,
                    ):
                        item = "<secret>"
                    elif re.fullmatch(r"(?i)(?:account|organization|org|user)_?(?:uuid|id)", key):
                        item = "<id>"
                    elif key.lower() in ("email", "e-mail"):
                        item = "<email>"
                result[label] = clean(item)
            return result
        return redact(value) if isinstance(value, str) else value

    def encode(line):
        return json.dumps(clean(grade.load_json(line)), ensure_ascii=True)

    if name.endswith(".jsonl"):
        return "".join(encode(line) + "\n" for line in text.split("\n") if line.strip())
    if name.endswith(".json"):
        return json.dumps(clean(grade.load_json(text)), indent=2, ensure_ascii=False) + "\n"
    return redact(text)


def fence(text: str) -> str:
    ticks = "`" * max(3, 1 + max(map(len, re.findall(r"`+", text)), default=0))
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
                out += [
                    f"**Tool call {idx} · {b.get('name')}{extra}:**",
                    "",
                    fence(str(shown)),
                    "",
                ]
            elif e.get("type") == "user" and b.get("type") == "tool_result":
                text = grade.result_text(b)
                out += [
                    "**Result:**" + (" (error)" if b.get("is_error") else ""),
                    "",
                    fence(text[:4000] + ("\n[… cut]" if len(text) > 4000 else "")),
                    "",
                ]
    return "<!-- markdownlint-disable MD010 MD013 -->\n\n" + "\n".join(out).rstrip() + "\n"


def render_run(rec: Path, evals: Path, dest: Path) -> dict:
    """Regrade in private scratch space. Never use a manifest value as a path."""
    m = grade.load_json((rec / "manifest.json").read_text(encoding="utf-8"))
    if not re.fullmatch(r"[a-f0-9]{12}", rec.name) or m["token"] != rec.name:
        raise ValueError("invalid record identity")
    work = Path(m["repo"]).parent
    if not work.is_absolute() or work == Path("/"):
        raise ValueError("invalid work path")
    redact = make_redactor(evals, work, rec)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        for name in (*FILES, "stream.jsonl"):
            src = rec / name
            if src.is_symlink() or not src.is_file():
                raise ValueError(f"missing or linked input: {name}")
            text = redact_record(name, src.read_text(encoding="utf-8"), redact)
            if LEFTOVER.search(text):
                raise ValueError(f"possible secret in {name}")
            (scratch / name).write_text(text, encoding="utf-8")
        g = grade.grade_run(scratch)
        expected = redact_record("grade.json", json.dumps(grade.grade_run(rec)), redact)
        if g != grade.load_json(expected):
            raise ValueError(f"redaction changed grade for {rec.name}")
        mm = grade.load_json((scratch / "manifest.json").read_text(encoding="utf-8"))
        report = transcript(scratch, g, mm)
        dest.mkdir()
        for name in FILES:
            (dest / name).write_bytes((scratch / name).read_bytes())
        (dest / "grade.json").write_text(json.dumps(g, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (dest / "transcript.md").write_text(report, encoding="utf-8")
        return g


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("records", nargs="+", type=Path)
    ap.add_argument(
        "--evals",
        type=Path,
        default=Path(os.environ.get("EVALS", Path.home() / ".cache/eqk-s6-evals")),
    )
    ap.add_argument(
        "--no-debug",
        action="store_true",
        help="compatibility flag, logs are always excluded",
    )
    a = ap.parse_args(argv)
    evals = a.evals.expanduser().resolve()
    out = a.out.resolve()
    if a.out.is_symlink() or out.exists() or out.is_relative_to(evals / "records"):
        ap.error("choose a new directory outside the records tree")
    records = []
    for path in a.records:
        source = path.resolve()
        if out.is_relative_to(source):
            ap.error("output overlaps input")
        group = grade.record_dirs([source])
        if not group or (source not in group and any(p.is_dir() and p not in group for p in source.iterdir())):
            ap.error("empty or incomplete input batch")
        records.extend(group)
    if len({rec.name for rec in records}) != len(records) or any(rec.is_symlink() for rec in records):
        ap.error("duplicate or linked record")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "bundle"
        stage.mkdir(mode=0o700)
        grades = [render_run(rec, evals, stage / rec.name) for rec in records]
        with (stage / "grades.jsonl").open("w", encoding="utf-8") as f:
            for g in grades:
                f.write(json.dumps(g, ensure_ascii=True) + "\n")
        summary = grade.summarize(grades)
        (stage / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        stage.rename(out)
    print(grade.format_summary(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
