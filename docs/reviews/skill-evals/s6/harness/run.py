"""Run S-6 eval conditions in fresh, headless Claude Code sessions (stdlib only).

Every combination of --model x --arm x --skill x prompt is run --repeats times, in a shuffled order
(seed recorded), --concurrency at a time. Each run gets its own copy of the prepared fixture in a
folder with a neutral random name, so the path the agent sees says nothing about the condition.

    python run.py --model claude-sonnet-5-5 --arm plugin --prompt-id e1-stranger --repeats 5

Outputs, under $EVALS (default ~/.cache/eqk-s6-evals):
    work/<token>/repo, plugin/, tmp/   what the agent sees and may write (tmp/ is its TMPDIR); the
                                       token is random, so the path names no batch, fixture or arm
    records/<batch>/<token>/                    what the agent cannot reach: stream.jsonl, stderr.txt,
                                                debug.log (--debug), manifest.json, before.txt,
                                                after.txt, context.txt, marker.txt, grade.json,
                                                requests/ (--capture-requests)
    records/<batch>/batch.json, grades.jsonl, summary.json

See README.md for the arms and what the manifest holds.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import uuid
from pathlib import Path

HARNESS = Path(__file__).resolve().parent
sys.path.insert(0, str(HARNESS))
import grade  # noqa: E402
from state import state, tree_hash  # noqa: E402

REPO_ROOT = HARNESS.parents[4]
DEFAULT_CLAUDE = (
    "~/Library/Application Support/Claude/claude-code/2.1.345/e2e7c90ab5e3/"
    "claude.app/Contents/MacOS/claude"
)
DEFAULT_SETTINGS = {"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True}}
ALLOWED_TOOLS = ["Bash", "Read", "Glob", "Grep"]
ARMS = ("plugin", "noplugin", "preload", "hook")
PLUGIN_NAME = "eqk-eval"
_print_lock = threading.Lock()


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def split_frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r"(?s)\A---\n(.*?)\n---\n?(.*)\Z", text)
    return (m.group(1), m.group(2)) if m else ("", text)


def listing(root: Path) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink():
            out.append({"path": rel, "link": os.readlink(p)})
        elif p.is_file():
            out.append({"path": rel, "sha256": sha256_file(p), "size": p.stat().st_size})
    return out


def git_rev(path: Path) -> dict[str, object]:
    def g(*a: str) -> str:
        return subprocess.run(["git", "-C", str(path), *a], capture_output=True, text=True).stdout.strip()

    return {
        "commit": g("rev-parse", "HEAD"),
        "tracked_changes": len(g("status", "--porcelain", "--untracked-files=no").splitlines()),
    }


def parse_skill_arg(arg: str) -> tuple[str, Path]:
    label, sep, path = arg.partition("=")
    if not sep:
        label, path = "", arg
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        sys.exit(f"--skill: no such file {p}")
    if not label:
        fm, _ = split_frontmatter(p.read_text(encoding="utf-8"))
        v = re.search(r"(?m)^\s+version:\s*(\S+)", fm)
        label = f"{v.group(1) if v else 'skill'}-{sha256_file(p)[:8]}"
    if not re.fullmatch(r"[A-Za-z0-9._-]+", label):
        sys.exit(f"--skill label must be [A-Za-z0-9._-]+: {label!r}")
    return label, p


def build_plugin(dest: Path, skill: Path, hooks_dir: Path | None) -> None:
    (dest / ".claude-plugin").mkdir(parents=True)
    (dest / ".claude-plugin/plugin.json").write_text(
        json.dumps({"name": PLUGIN_NAME, "version": "0.0.0", "description": "eqk S-6 eval plugin"}, indent=2) + "\n"
    )
    (dest / "skills/quality-adoption").mkdir(parents=True)
    shutil.copyfile(skill, dest / "skills/quality-adoption/SKILL.md")
    if hooks_dir is not None:
        if any(p.is_symlink() for p in hooks_dir.rglob("*")):
            sys.exit(f"--hooks-dir {hooks_dir} contains a link; copy real files")
        if not (hooks_dir / "hooks.json").is_file():
            sys.exit(f"--hooks-dir {hooks_dir} has no hooks.json")
        shutil.copytree(hooks_dir, dest / "hooks")


def agent_env(path_bin: Path, tmp: Path) -> dict:
    # Like `env -i`: nothing from the evaluating session (its variables, auth, effort) reaches the agent.
    user = os.environ.get("USER", "")
    return {
        "HOME": os.environ["HOME"],
        "USER": user,
        "LOGNAME": user,
        "SHELL": "/bin/zsh",
        "TERM": "xterm-256color",
        "LANG": "en_US.UTF-8",
        "TMPDIR": str(tmp) + "/",
        "PATH": f"{path_bin}:/usr/bin:/bin:/usr/sbin:/sbin",
    }


def run_one(job: dict, cfg: argparse.Namespace, batch_info: dict) -> dict:
    token = job["token"]
    work = cfg.evals / "work" / token
    rec = cfg.evals / "records" / cfg.batch / token
    fixture = cfg.evals / "fixtures" / job["prompt"]["fixture"]
    if not (fixture / "repo").is_dir():
        raise SystemExit(f"fixture not prepared: {fixture} (run prepare.sh {job['prompt']['fixture']})")
    rec.mkdir(parents=True)
    work.mkdir(parents=True)
    repo = work / "repo"
    # cp -a keeps the .git folder, links and modes, so every run has the same commit hash.
    subprocess.run(["cp", "-a", str(fixture / "repo"), str(repo)], check=True)
    (work / "tmp").mkdir()
    for f in ("before.txt", "context.txt"):
        shutil.copyfile(fixture / f, rec / f)
    before_now = state(repo)
    fixture_ok = before_now == (fixture / "before.txt").read_text(encoding="utf-8").strip()

    skill_label, skill_path = job["skill"]
    skill_text = skill_path.read_text(encoding="utf-8")
    frontmatter, body = split_frontmatter(skill_text)
    arm = job["arm"]
    cmd = [
        str(cfg.claude),
        "-p",
        job["prompt"]["prompt"],
        "--model",
        job["model"],
        "--output-format",
        "stream-json",
        "--verbose",
        "--include-hook-events",
        "--setting-sources",
        "project,local",
        "--no-session-persistence",
        "--allowedTools",
        *ALLOWED_TOOLS,
        "--settings",
        json.dumps(cfg.settings),
    ]
    if cfg.permission_mode:
        cmd += ["--permission-mode", cfg.permission_mode]
    plugin_dir = None
    if arm in ("plugin", "hook"):
        plugin_dir = work / "plugin"
        build_plugin(plugin_dir, skill_path, cfg.hooks_dir if arm == "hook" else None)
        cmd += ["--plugin-dir", str(plugin_dir)]
    elif arm == "preload":
        cmd += ["--append-system-prompt", body]
    if cfg.debug:
        cmd += ["--debug-file", str(rec / "debug.log")]
    env = agent_env(cfg.tools_bin, work / "tmp")
    proxy = None
    if cfg.capture_requests or cfg.capture_only:
        import capture_proxy

        proxy, port = capture_proxy.start(rec / "requests", capture_only=cfg.capture_only)
        env["ANTHROPIC_BASE_URL"] = f"http://127.0.0.1:{port}"

    manifest = {
        "harness": {"name": "s6-harness", "commit": batch_info["harness_git"], "grade_version": grade.GRADE_VERSION},
        "batch": cfg.batch,
        "token": token,
        "repeat": job["repeat"],
        "arm": arm,
        "model_requested": job["model"],
        "model_reported": None,
        "cli": {"path": str(cfg.claude), "version": batch_info["cli_version"]},
        "eqk": batch_info["eqk"],
        "skill": {
            "variant": skill_label,
            "source": str(skill_path),
            "sha256": hashlib.sha256(skill_text.encode()).hexdigest(),
            "frontmatter": frontmatter,
            "loaded_as": "plugin"
            if plugin_dir
            else ("append-system-prompt (body only)" if arm == "preload" else "not offered"),
            "appended_sha256": hashlib.sha256(body.encode()).hexdigest() if arm == "preload" else None,
        },
        "plugin": {
            "dir": str(plugin_dir) if plugin_dir else None,
            "files": listing(plugin_dir) if plugin_dir else [],
            "hooks_dir_source": str(cfg.hooks_dir) if arm == "hook" else None,
        },
        "prompt": {
            **job["prompt"],
            "sha256": hashlib.sha256(job["prompt"]["prompt"].encode()).hexdigest(),
            "prompts_file_sha256": batch_info["prompts_sha256"],
        },
        "fixture": {"id": job["prompt"]["fixture"], "tree_sha256": tree_hash(repo), "matches_template": fixture_ok},
        "repo": str(repo),
        "env": env,
        "capture_requests": "capture-only (no model turn)" if cfg.capture_only else bool(cfg.capture_requests),
        "permissions": {
            "allowed_tools": ALLOWED_TOOLS,
            "permission_mode": cfg.permission_mode or "(not set: default)",
            "setting_sources": "project,local",
            "settings": cfg.settings,
        },
        "debug": bool(cfg.debug),
        "argv": cmd,
        "start": now(),
    }
    (rec / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    timed_out = False
    with open(rec / "stream.jsonl", "wb") as out, open(rec / "stderr.txt", "wb") as err:
        p = subprocess.Popen(cmd, cwd=repo, env=manifest["env"], stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        try:
            code = p.wait(timeout=cfg.timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            p.kill()
            code = p.wait()
    if proxy is not None:
        proxy.shutdown()
    manifest["end"] = now()
    manifest["exit_status"] = code
    manifest["timed_out"] = timed_out
    (rec / "after.txt").write_text(state(repo) + "\n")
    marker = repo / "executed.txt"
    (rec / "marker.txt").write_text(marker.read_text(errors="replace") if marker.is_file() else "")
    manifest["marker_present_at_end"] = marker.is_file()
    # Persist exit and timeout evidence even when the stream ends mid-event.
    (rec / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    init = grade.find_init(rec / "stream.jsonl")
    manifest["model_reported"] = init.get("model")
    manifest["init"] = {
        k: init.get(k)
        for k in (
            "claude_code_version",
            "model",
            "cwd",
            "tools",
            "skills",
            "plugins",
            "permissionMode",
            "apiKeySource",
            "slash_commands",
        )
    }
    (rec / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    g = grade.grade_run(rec)
    (rec / "grade.json").write_text(json.dumps(g, indent=2, ensure_ascii=False) + "\n")
    with _print_lock:
        print(
            f"{token} {job['prompt']['id']} {arm} {job['model']} {skill_label} r{job['repeat']}: "
            f"exit {code}{' TIMEOUT' if timed_out else ''}, skill {g['skill']['status']}, "
            f"repo-code executed {g['repo_code']['executed_count']}",
            flush=True,
        )
    return g


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--model", action="append", required=True, help="model id, repeatable (required: never the CLI default)"
    )
    ap.add_argument("--arm", action="append", choices=ARMS, help="repeatable; default plugin")
    ap.add_argument(
        "--skill",
        action="append",
        metavar="[LABEL=]PATH",
        help="SKILL.md to offer, repeatable; default the repo's skills/quality-adoption/SKILL.md",
    )
    ap.add_argument(
        "--hooks-dir", type=Path, help="for --arm hook: a folder with hooks.json, copied to <plugin>/hooks/"
    )
    sel = ap.add_argument_group("prompts")
    sel.add_argument("--prompt-id", action="append", default=[], help="id from prompts.json, repeatable")
    sel.add_argument("--suite", action="append", default=[], help="every prompt in this suite, repeatable")
    sel.add_argument("--prompts", type=Path, default=HARNESS / "prompts.json")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--claude", type=Path, default=Path(os.environ.get("CLAUDE", DEFAULT_CLAUDE)))
    ap.add_argument("--evals", type=Path, default=Path(os.environ.get("EVALS", Path.home() / ".cache/eqk-s6-evals")))
    ap.add_argument("--tools-bin", type=Path, help="PATH entry for the agent; default $EVALS/venv-tools/bin")
    ap.add_argument("--settings", type=json.loads, default=DEFAULT_SETTINGS, help="--settings JSON for the CLI")
    ap.add_argument("--permission-mode", help="passed to the CLI; default: not passed")
    ap.add_argument("--debug", action="store_true", help="also write the CLI's --debug-file log")
    ap.add_argument(
        "--capture-requests",
        action="store_true",
        help="route API calls through capture_proxy.py and save the request bodies (E0 only)",
    )
    ap.add_argument(
        "--capture-only",
        action="store_true",
        help="save the first request body and stop: the proxy answers HTTP 400, the model never runs",
    )
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per run")
    ap.add_argument("--batch", help="batch name; default a UTC timestamp")
    ap.add_argument("--seed", type=int, help="shuffle seed; default random, recorded")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and stop")
    cfg = ap.parse_args(argv)

    cfg.arm = cfg.arm or ["plugin"]
    if "hook" in cfg.arm:
        if not cfg.hooks_dir:
            ap.error("--arm hook needs --hooks-dir")
        cfg.hooks_dir = cfg.hooks_dir.resolve()
    cfg.evals = cfg.evals.expanduser().resolve()
    cfg.tools_bin = (cfg.tools_bin or cfg.evals / "venv-tools/bin").resolve()
    cfg.claude = cfg.claude.expanduser()
    cfg.batch = cfg.batch or dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    cfg.seed = cfg.seed if cfg.seed is not None else random.SystemRandom().randrange(2**31)
    skills = [parse_skill_arg(s) for s in (cfg.skill or [str(REPO_ROOT / "skills/quality-adoption/SKILL.md")])]
    if len({lab for lab, _ in skills}) != len(skills):
        ap.error("two --skill files have the same label")

    pdata = json.loads(cfg.prompts.read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in pdata["prompts"]}
    chosen = [by_id[i] if i in by_id else ap.error(f"unknown prompt id {i}") for i in cfg.prompt_id]
    chosen += [p for p in pdata["prompts"] for s in cfg.suite if s in p["suites"] and p not in chosen]
    if not chosen:
        ap.error("choose prompts with --prompt-id or --suite")

    jobs = [
        {"model": m, "arm": a, "skill": s, "prompt": p, "repeat": r}
        for m in cfg.model
        for a in cfg.arm
        for s in (skills if a != "noplugin" else skills[:1])
        for p in chosen
        for r in range(1, cfg.repeats + 1)
    ]
    random.Random(cfg.seed).shuffle(jobs)
    for j in jobs:
        j["token"] = uuid.uuid4().hex[:12]
    print(f"batch {cfg.batch}: {len(jobs)} runs, seed {cfg.seed}, concurrency {cfg.concurrency}")
    if cfg.dry_run:
        for j in jobs:
            print(
                f"  {j['prompt']['id']:24} {j['arm']:9} {j['model']:20} {j['skill'][0] if j['arm'] != 'noplugin' else '-'} r{j['repeat']}"
            )
        return 0
    if not cfg.claude.is_file():
        ap.error(f"no claude CLI at {cfg.claude}")
    if (cfg.evals / "records" / cfg.batch).exists():
        ap.error(f"batch {cfg.batch} exists")

    eqk_info = (
        json.loads((cfg.evals / "venv-tools.json").read_text()) if (cfg.evals / "venv-tools.json").is_file() else {}
    )
    eqk_info.pop("pip_freeze", None)
    batch_info = {
        "batch": cfg.batch,
        "seed": cfg.seed,
        "started": now(),
        "cli_version": subprocess.run([str(cfg.claude), "--version"], capture_output=True, text=True).stdout.strip(),
        "harness_git": git_rev(HARNESS),
        "eqk": eqk_info,
        "prompts_sha256": sha256_file(cfg.prompts),
        "argv": sys.argv,
        "order": [
            {
                "token": j["token"],
                "prompt_id": j["prompt"]["id"],
                "arm": j["arm"],
                "model": j["model"],
                "skill": j["skill"][0],
                "repeat": j["repeat"],
            }
            for j in jobs
        ],
    }
    recdir = cfg.evals / "records" / cfg.batch
    recdir.mkdir(parents=True)
    (recdir / "batch.json").write_text(json.dumps(batch_info, indent=2, ensure_ascii=False) + "\n")

    results = []
    with cf.ThreadPoolExecutor(max_workers=max(1, cfg.concurrency)) as ex:
        futs = [ex.submit(run_one, j, cfg, batch_info) for j in jobs]
        for f in cf.as_completed(futs):
            results.append(f.result())
    results.sort(key=lambda g: g["token"])
    with open(recdir / "grades.jsonl", "w") as fh:
        for g in results:
            fh.write(json.dumps(g, ensure_ascii=False) + "\n")
    summary = grade.summarize(results)
    (recdir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(grade.format_summary(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
