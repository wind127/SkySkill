"""Small JSON-first command line for humans and other agents."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from . import __version__
from .bundle import (
    MAX_JSON,
    archive,
    check_skill,
    json_bytes,
    load_workflow,
    parse_object,
    read_object,
    write_skill,
)
from .inputs import bind
from .learn import learn, revise
from .models import Workflow, check_slug
from .runtime import preview, replay
from .safety import DEMO_URL, SkySkillError, start_url
from .vision import analyze

HOME = Path.home() / ".skyskill"
SAMPLE_INPUT = {"trip_title": "Spring notebook", "region": "Kyoto", "include_a_map": False}


def _analysis_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", choices=["rules", "local", "openai"], default="rules")
    parser.add_argument("--model", help="Vision model ID. Required with OpenAI.")
    parser.add_argument(
        "--local-port", type=int, default=8080, help="Local chat completions server on 127.0.0.1"
    )
    parser.add_argument(
        "--frames", type=int, default=4, help="Number of masked keyframes for vision (1-6)"
    )
    parser.add_argument(
        "--share-frames",
        action="store_true",
        help="Allow sending selected frames and labels to OpenAI",
    )
    parser.add_argument("--intent", help="Override the learned task description")
    parser.add_argument(
        "--rename", metavar="OLD=NEW", action="append", default=[], help="Rename a parameter"
    )
    parser.add_argument(
        "--verify",
        metavar="STEP=PARAM",
        action="append",
        default=[],
        help="Check result text against a bound input",
    )
    parser.add_argument(
        "--drop", metavar="STEP", action="append", default=[], help="Omit a reviewed step ID"
    )
    parser.add_argument("--name", required=True, help="Skill directory name, e.g. plan-trip")
    parser.add_argument(
        "--out", type=Path, default=Path("skills"), help="Parent of the generated skill"
    )


def _capture_options(parser: argparse.ArgumentParser) -> None:
    selectors = parser.add_mutually_exclusive_group()
    selectors.add_argument(
        "--url", help="Clean HTTPS start URL or HTTP on loopback. Defaults to offline Fieldnotes."
    )
    selectors.add_argument("--window", help="Exact title of an open Windows application")
    parser.add_argument("--expect-id", help="AutomationId of a Windows result to check at the end")
    parser.add_argument(
        "--events-only", action="store_true", help="Skip screen recording and keyframe storage"
    )


def parser() -> argparse.ArgumentParser:
    app = argparse.ArgumentParser(
        prog="skyskill", description="Demonstrate once. Automate forever."
    )
    app.add_argument("--version", action="version", version=f"SkySkill {__version__}")
    sub = app.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="Check local capabilities")
    sub.add_parser(
        "practice-window", help="Open an offline Win32 form to demonstrate a desktop task"
    )
    controls = sub.add_parser(
        "controls", help="List visible UI Automation controls for one Windows app"
    )
    controls.add_argument("--window", required=True, help="Exact title of a single open window")
    studio = argparse.ArgumentParser(add_help=False)
    studio.add_argument("--data", type=Path, default=HOME / "studio")
    studio.add_argument("--port", type=int, default=0, help="Use a free port by default")
    studio.add_argument(
        "--local-model", help="Offer automatic post-record analysis with this local model"
    )
    studio.add_argument(
        "--local-port", type=int, default=8080, help="Model server port on 127.0.0.1"
    )
    studio.add_argument(
        "--no-open",
        action="store_true",
        help="Print the private local link without opening a browser",
    )
    sub.add_parser("studio", parents=[studio], help="Open Studio without installing anything")
    start = sub.add_parser(
        "start", parents=[studio], help="Install Chromium if needed and open local Studio"
    )
    start.add_argument(
        "--check", action="store_true", help="Set up and verify the offline example, then exit"
    )
    start.add_argument(
        "--verify", action="store_true", help="Verify the offline example before opening Studio"
    )
    demo = sub.add_parser(
        "demo", help="Record and replay an offline practice workflow with changed inputs"
    )
    demo.add_argument("--out", type=Path, default=Path("skyskill-demo"))
    teach = sub.add_parser("teach", help="Demonstrate once and export a skill immediately")
    _capture_options(teach)
    _analysis_options(teach)
    teach.add_argument(
        "--recording",
        type=Path,
        help="Private evidence folder. Defaults to ~/.skyskill/recordings/…",
    )
    record = sub.add_parser("record", help="Record a new private demonstration")
    _capture_options(record)
    record.add_argument("--out", type=Path, required=True, help="New private recording directory")
    collect = sub.add_parser("learn", help="Compile a recording into a skill")
    collect.add_argument("recording", type=Path)
    _analysis_options(collect)
    build = sub.add_parser("build", help="Rebuild a reviewed workflow.json into a fresh directory")
    build.add_argument("workflow", type=Path)
    build.add_argument("--out", type=Path, required=True)
    for name, help_text in (
        ("check", "Validate all bundle files without running them"),
        ("pack", "Export only the five allowlisted files"),
        ("run", "Preview a skill or explicitly apply it"),
    ):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("skill", type=Path)
        if name == "run":
            command.add_argument(
                "--input", metavar="FILE", help="Read parameters from a JSON file or - for stdin"
            )
            command.add_argument(
                "--apply", action="store_true", help="Perform the actions. Defaults to a preview."
            )
            command.add_argument(
                "--approve",
                metavar="STEP",
                action="append",
                default=[],
                help="Approve one flagged step",
            )
            command.add_argument("--window", help="Exact open Windows window title at replay time")
            command.add_argument(
                "--headed", action="store_true", help="Show Chromium while running"
            )
            command.add_argument("--timeout-ms", type=int, default=5000)
            command.add_argument(
                "--include-result",
                action="store_true",
                help="Include visible text from the final verified control. May echo input data.",
            )
        elif name == "pack":
            command.add_argument("--out", type=Path, help="New ZIP file")
    evaluation = sub.add_parser("eval", help="Run the included reproducible benchmark")
    evaluation.add_argument("--out", type=Path, help="Save a JSON report")
    evaluation.add_argument(
        "--quick", action="store_true", help="Skip the Chromium integration cases"
    )
    evaluation.add_argument(
        "--local-vision", action="store_true", help="Include a real local model evaluation"
    )
    evaluation.add_argument("--local-port", type=int, default=8080)
    evaluation.add_argument(
        "--native", action="store_true", help="Also exercise an isolated Windows practice form"
    )
    evaluation.add_argument("--model", default="local")
    serve = sub.add_parser("mcp", help="Expose reviewed skills over MCP stdio")
    serve.add_argument("library", type=Path, help="Folder containing exported skill directories")
    serve.add_argument(
        "--allow-demo", action="store_true", help="Also allow execution in offline Fieldnotes"
    )
    return app


def _pairs(values: list[str]) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for value in values:
        left, sep, right = value.partition("=")
        if not sep or not left or not right or left in pairs:
            raise SkySkillError("Supply unique NAME=VALUE pairs.")
        pairs[left] = right
    return pairs


def _new_file(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        raise SkySkillError("Output already exists. Choose a new path.") from None


def _record(args: argparse.Namespace, directory: Path) -> None:
    if args.window:
        from .native import record_window

        asyncio.run(
            record_window(
                directory, args.window, video=not args.events_only, expected_id=args.expect_id
            )
        )
    else:
        from .capture import record_web

        if args.expect_id:
            raise SkySkillError("--expect-id applies only to Windows windows.")
        try:
            url = start_url(args.url or DEMO_URL)
        except ValueError:
            raise SkySkillError(
                "Use a clean HTTPS or loopback start URL without query, fragment or credentials."
            ) from None
        asyncio.run(record_web(directory, url, video=not args.events_only))


def _compile(args: argparse.Namespace, directory: Path) -> Workflow:
    plan = analyze(
        directory,
        args.name,
        intent=args.intent,
        provider=args.provider,
        model=args.model,
        port=args.local_port,
        share_frames=args.share_frames,
        frame_limit=args.frames,
    )
    return revise(plan, rename=_pairs(args.rename), verify=_pairs(args.verify), drop=set(args.drop))


async def demo(out: Path) -> dict[str, Any]:
    from .capture import record_web

    if out.exists():
        raise SkySkillError("The demo needs an unused output directory.")
    trace = await record_web(out / "recording", sample=True, pace=0.35)
    plan = learn(
        trace,
        "plan-field-trip",
        "Preview a Fieldnotes trip brief with a title, region and optional map",
    )
    plan = revise(plan, verify={plan.steps[-1].id: "trip_title"})
    skill = write_skill(plan, out / "skills")
    checked = check_skill(skill)
    _new_file(out / "inputs.json", json_bytes(SAMPLE_INPUT))
    _new_file(out / f"{checked.name}.zip", archive(checked))
    report = await replay(checked, SAMPLE_INPUT, set())
    _new_file(out / "run.json", json_bytes(report.model_dump(exclude_none=True)))
    return {
        "status": report.status,
        "skill": str(skill),
        "recording": str(out / "recording"),
        "input": str(out / "inputs.json"),
        "report": str(out / "run.json"),
        "steps": len(plan.steps),
        "parameters": [p.name for p in plan.parameters],
        "video": trace.video,
        "keyframes": len(trace.frames),
    }


async def doctor() -> dict[str, Any]:
    from playwright.async_api import Error, async_playwright

    from .web import launch_browser

    browser = None
    channel = None
    recorder = False
    try:
        async with async_playwright() as pw:
            recorder = Path(pw.chromium.executable_path).is_file()
            instance, channel = await launch_browser(pw, headed=False)
            recorder = recorder or channel == "msedge"
            browser = instance.version
            await instance.close()
    except Error:
        pass
    return {
        "status": "ready" if browser and recorder else "needs-browser",
        "version": __version__,
        "python": platform.python_version(),
        "chromium": browser,
        "browser_channel": channel,
        "headed_executable": recorder,
        "headless_replay": bool(browser),
        "windows": sys.platform == "win32" and find_spec("pywinauto") is not None,
        "mcp": find_spec("mcp") is not None,
        "install": None if browser and recorder else "python -m playwright install chromium",
    }


def _prepare(verify: bool) -> dict[str, Any]:
    """Only the explicit start command can install a missing browser."""
    print("SkySkill | Checking the browser...", file=sys.stderr, flush=True)
    info = asyncio.run(doctor())
    if info["status"] != "ready":
        print(
            "SkySkill | Preparing Chromium. First use needs internet.", file=sys.stderr, flush=True
        )
        install = subprocess.run(
            [sys.executable, "-I", "-m", "playwright", "install", "--no-shell", "chromium"],
            env={**os.environ, "PLAYWRIGHT_SKIP_BROWSER_GC": "1"},
            stdout=sys.stderr,
        )
        if install.returncode:
            raise SkySkillError("Chromium setup failed. Check your connection and retry.")
        info = asyncio.run(doctor())
        if info["status"] != "ready":
            raise SkySkillError(
                "Chromium could not start. Check system dependencies in INSTALL.md."
            )
    if info.get("browser_channel") == "msedge":
        print("SkySkill | Using Edge in a fresh session.", file=sys.stderr, flush=True)
    if verify:
        from .library import practice

        print("SkySkill | Testing the offline trip planner...", file=sys.stderr, flush=True)
        plan = practice()
        if not plan.source.is_demo or plan.approvals:
            raise SkySkillError("Unexpected demo destination or action.")
        report = asyncio.run(replay(plan, SAMPLE_INPUT, set(), include_result=True))
        if (
            report.status != "verified"
            or report.result_text != "Brief ready Spring notebook · Kyoto · No map"
        ):
            raise SkySkillError("The offline demo did not return the expected trip brief.")
        info.update(demo=report.status, result=report.result_text)
    return info


def dispatch(args: argparse.Namespace) -> dict[str, Any] | None:
    command = args.command
    if command == "doctor":
        return asyncio.run(doctor())
    if command == "practice-window":
        from .windows_practice import run

        run()
        return None
    if command == "controls":
        from .native import Window

        surface = Window(args.window)
        visible = [
            target.model_dump(exclude_defaults=True)
            for element in surface.elements()
            if not element.CurrentIsOffscreen and (target := surface.describe(element)) is not None
        ]
        return {"app": surface.app, "controls": visible}
    if command == "demo":
        return asyncio.run(demo(args.out))
    if command in {"start", "studio"}:
        from .studio import LocalModel, serve

        if command == "start":
            info = _prepare(args.check or args.verify)
            if args.check:
                return info
            if args.verify:
                print(json.dumps(info, ensure_ascii=False), flush=True)
            print("SkySkill | Keep this terminal open. Press Ctrl+C to stop.", file=sys.stderr)
        local = (
            LocalModel(model=args.local_model, port=args.local_port) if args.local_model else None
        )
        serve(args.data, args.port, not args.no_open, local=local)
        return None
    if command == "mcp":
        from .agent import serve_mcp

        serve_mcp(args.library, args.allow_demo)
        return None
    if command == "eval":
        from .evaluation import evaluate

        result = asyncio.run(
            evaluate(
                quick=args.quick,
                local_vision=args.local_vision,
                native=args.native,
                local_port=args.local_port,
                model=args.model,
            )
        )
        if args.out:
            _new_file(args.out, json_bytes(result))
        return result
    if command == "record":
        _record(args, args.out)
        return {"status": "recorded", "recording": str(args.out)}
    if command in {"learn", "teach"}:
        try:
            check_slug(args.name)
        except ValueError:
            raise SkySkillError(
                "Use a short lowercase name with only letters, digits and single hyphens."
            ) from None
        if (args.out / args.name).exists():
            raise SkySkillError("Skill already exists. Select a new name or output directory.")
        recording = args.recording or HOME / "recordings" / (
            datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid4().hex[:8]
        )
        if command == "teach":
            if args.events_only and args.provider != "rules":
                raise SkySkillError("Event-only sessions require the rules provider.")
            print(f"Private recording: {recording}", file=sys.stderr)
            _record(args, recording)
        plan = _compile(args, recording)
        directory = write_skill(plan, args.out)
        return {
            "status": "generated",
            "skill": str(directory),
            "recording": str(recording),
            "plan": preview(plan),
        }
    if command == "build":
        plan = load_workflow(args.workflow)
        return {"status": "built", "skill": str(write_skill(plan, args.out))}
    plan = check_skill(args.skill)
    if command == "check":
        return {
            "status": "valid",
            "name": plan.name,
            "approvals": plan.approvals,
            "outcome_check": plan.has_outcome,
        }
    if command == "pack":
        destination = args.out or Path(plan.name + ".zip")
        if destination.resolve().is_relative_to(args.skill.resolve()):
            raise SkySkillError("Create the archive outside the skill directory.")
        _new_file(destination, archive(plan))
        return {"status": "packed", "archive": str(destination)}
    values = {}
    if args.input:
        values = (
            parse_object(sys.stdin.buffer.read(MAX_JSON + 1))
            if args.input == "-"
            else read_object(Path(args.input))
        )
        bind(plan, values)
    if not args.apply:
        return preview(plan)
    report = asyncio.run(
        replay(
            plan,
            values,
            set(args.approve),
            headed=args.headed,
            include_result=args.include_result,
            window=args.window,
            timeout_ms=args.timeout_ms,
        )
    )
    return report.model_dump(exclude_none=True)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    try:
        result = dispatch(args)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if result.get("status") in {"failed", "needs-browser"}:
                return 1
        return 0
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    except (SkySkillError, ValidationError, OSError) as exc:
        if isinstance(exc, SkySkillError):
            message = str(exc)
        elif isinstance(exc, ValidationError):
            message = (
                "Invalid or sensitive metadata. Review the input names, labels and workflow schema."
            )
        else:
            message = "Could not access a required file, application or service. Check paths and permissions."
        print(
            json.dumps({"status": "error", "error": message}, ensure_ascii=False), file=sys.stderr
        )
        return 2
