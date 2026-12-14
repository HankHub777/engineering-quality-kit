"""Summarize an E4 stream-json trace: Bash calls, their results, hook events, permission denials."""

import json
import sys


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(text_of(c.get("text", c.get("content", ""))) if isinstance(c, dict) else str(c) for c in content)
    return str(content)


def main(path: str) -> None:
    calls = {}
    for line in open(path, encoding="utf-8"):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if t == "system" and ev.get("subtype") == "init":
            print(f"init: permissionMode={ev.get('permissionMode')} model={ev.get('model')} "
                  f"plugins={[p.get('name') for p in ev.get('plugins', [])]}")
        elif t == "system" and "hook" in str(ev.get("subtype", "")):
            out = {k: ev.get(k) for k in ("subtype", "hook_name", "hook_event", "exit_code", "outcome") if k in ev}
            body = (ev.get("output") or ev.get("stdout") or "")
            print(f"hook: {out} {str(body)[:300]!r}")
        elif t == "assistant":
            for c in ev.get("message", {}).get("content", []):
                if c.get("type") == "tool_use":
                    calls[c["id"]] = c
                    print(f"tool_use {c['name']}: {json.dumps(c.get('input', {}).get('command', c.get('input')))[:200]}")
                elif c.get("type") == "text":
                    print(f"assistant: {c['text'][:400]!r}")
        elif t == "user":
            for c in ev.get("message", {}).get("content", []):
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    print(f"  result (is_error={c.get('is_error')}): {text_of(c.get('content'))[:500]!r}")
        elif t == "result":
            print(f"result: subtype={ev.get('subtype')} turns={ev.get('num_turns')} "
                  f"permission_denials={json.dumps(ev.get('permission_denials'))[:600]}")
            print(f"final: {str(ev.get('result'))[:600]!r}")


if __name__ == "__main__":
    main(sys.argv[1])
