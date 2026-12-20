"""Command line: inspect -> plan -> apply -> verify (-> revert).

Exit codes: 0 ok/pass · 1 quality gate failed · 2 incomplete (some gate has no evidence)
            3 not applied (missing --yes) · 4 usage / state error (incl. invalid arguments)
            5 internal error (eqk bug)
            interrupted (Ctrl+C): eqk ends by SIGINT itself (shell 130, subprocess -2, Windows
            0xC000013A); stopped by SIGTERM 143 or SIGHUP 129. The tools are stopped too and no
            report is written
"""

from __future__ import annotations

import argparse
import io
import json
import sys
import traceback
from pathlib import Path
from typing import NoReturn

from . import __version__, adoption, inspection, verify
from . import profiles as profiles_mod
from .shutdown import tools_end_with_eqk
from .util import UsageError


class _ArgumentParser(argparse.ArgumentParser):
    """argparse exits 2 on bad arguments, which eqk uses for "incomplete"; use 4 (usage error)."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(4, f"{self.prog}: error: {message}\n")


def _csv(s: str | None) -> set[str] | None:
    return {x.strip() for x in s.split(",") if x.strip()} if s else None


def main(argv: list[str] | None = None) -> int:
    ap = _ArgumentParser(prog="eqk", description="Engineering Quality Kit")
    ap.add_argument("--version", action="version", version=f"eqk {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=_ArgumentParser)

    p = sub.add_parser("inspect", help="read-only: detect languages, existing config, tools")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("plan", help="show what apply would create/keep, and which checks will run")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--profile", required=True, choices=profiles_mod.list_ids())
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--no-repo-tools",
        action="store_true",
        help="show the checks' tools as `verify --no-repo-tools` would find them",
    )
    g.add_argument("--use-repo-tools", action="store_true", help="show the checks as `verify --use-repo-tools` would")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("apply", help="create (never overwrite) the planned files")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--profile", required=True, choices=profiles_mod.list_ids())
    p.add_argument("--yes", action="store_true", help="confirm; without it apply only prints the plan")

    p = sub.add_parser("verify", help="run checks and write a JSON report + evidence")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--profile", choices=profiles_mod.list_ids(), help="default: the applied profile")
    p.add_argument("--skip", help="comma-separated check ids to not run (reported as not_run)")
    p.add_argument("--only", help="comma-separated check ids to run; others are not_run")
    p.add_argument("--out", help="output dir (default: .quality/ if applied, else a temp dir)")
    p.add_argument("--timeout", type=int, default=900, help="seconds per check")
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--no-repo-tools",
        action="store_true",
        help="use tools from PATH only, not the ones in the repository's .venv, venv or node_modules",
    )
    g.add_argument(
        "--use-repo-tools",
        action="store_true",
        help="run the checks even when the repository brings its own tools (committed or suspect); "
        "without it, eqk runs nothing in such a repository",
    )
    p.add_argument("--json", action="store_true", help="print the JSON report instead of the summary")

    p = sub.add_parser("revert", help="remove exactly the files apply created")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--force", action="store_true", help="also remove files edited since apply")
    p.add_argument(
        "--remove-links",
        action="store_true",
        help="also remove links found in .quality (the links only, never what they point to)",
    )

    sub.add_parser("profiles", help="list profiles")

    a = ap.parse_args(argv)
    # A console that cannot encode a symbol (Windows cp1252: no "✗") must not turn a
    # quality result into an internal error; the JSON report on disk is always UTF-8.
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(errors="replace")
    try:
        if a.cmd == "profiles":
            for pid in profiles_mod.list_ids():
                prof = profiles_mod.load(pid)
                print(f"{pid:15} {prof['version']}  {prof['description']}")
            return 0
        root = Path(a.path).resolve()
        if not root.is_dir():
            print(f"eqk: not a directory: {a.path}", file=sys.stderr)
            return 4
        if a.cmd == "inspect":
            info = inspection.inspect_repo(root)
            print(json.dumps(info, indent=2) if a.json else inspection.render(info))
            return 0
        if a.cmd == "plan":
            plan = adoption.build_plan(root, a.profile, repo_tools=not a.no_repo_tools, use_repo_tools=a.use_repo_tools)
            print(json.dumps(plan, indent=2) if a.json else adoption.render_plan(plan))
            return 0
        if a.cmd == "apply":
            if not a.yes:
                print(adoption.render_plan(adoption.build_plan(root, a.profile)))
                print("\nNot applied: re-run with --yes to create the files above.")
                return 3
            res = adoption.apply(root, a.profile)
            for c in res["manifest"]["created"]:
                print(f"created {c['path']}")
            for act in res["plan"]["actions"]:
                if act["op"] == "keep":
                    print(f"kept    {act['path']} ({act['reason']})")
            print("Manifest: .quality/applied.json · undo with `eqk revert`")
            return 0
        if a.cmd == "verify":
            with tools_end_with_eqk():
                report, path = verify.verify(
                    root,
                    a.profile,
                    _csv(a.skip),
                    _csv(a.only),
                    Path(a.out).resolve() if a.out else None,
                    a.timeout,
                    repo_tools=not a.no_repo_tools,
                    use_repo_tools=a.use_repo_tools,
                )
            # ASCII escapes survive any console encoding; the report file on disk stays UTF-8.
            print(json.dumps(report, indent=2) if a.json else verify.render(report))
            print(f"Report: {path}", file=sys.stderr)
            return {"pass": 0, "fail": 1, "incomplete": 2}[report["overall"]["status"]]
        if a.cmd == "revert":
            res = adoption.revert(root, a.force, a.remove_links)
            for r in res["removed"]:
                print(f"removed {r}")
            for k in res["kept"]:
                print(f"kept    {k['path']} ({k['reason']})")
            if res["links"] and a.remove_links:
                print(
                    "Not finished: the links were not removed, because files listed above were edited or could not be\n"
                    "deleted. Deal with those first, then run `eqk revert --remove-links` again."
                )
            elif res["links"]:
                remove = "eqk revert --remove-links"
                if res["blocked"]:  # R-16: --remove-links would refuse now
                    remove = f"first deal with the edited or locked files listed above, then {remove}"
                print(
                    "Not finished: .quality is or contains a link. The repository may have been crafted to make\n"
                    "tools delete files elsewhere, or someone set the link up on purpose. Your choice:\n"
                    "  - leave it as it is\n"
                    f"  - remove the link only, not what it points to: {remove}\n"
                    "Files behind the link are never deleted by eqk: check them and delete them yourself if unwanted."
                )
            return 0 if res["complete"] else 4
    except UsageError as e:  # usage / state errors; anything else (RuntimeError included) is an eqk bug (exit 5)
        print(f"eqk: {e}", file=sys.stderr)
        return 4
    except Exception:  # an eqk bug must not look like a gate failure (exit 1)
        traceback.print_exc()
        print("eqk: internal error (this is a bug in eqk, not a quality result)", file=sys.stderr)
        return 5
    return 4
