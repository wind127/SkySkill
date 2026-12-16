"""Loopback-only Studio with per-launch credentials and revision-bound actions."""

from __future__ import annotations

import asyncio
import os
import secrets
import socket
import sys
import threading
import webbrowser
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import uvicorn
from pydantic import Field, StrictBool, ValidationError
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from . import __version__
from .bundle import archive, load_trace, parse_object
from .capture import WebCapture
from .library import Changes, Library, fingerprint
from .media import Recording
from .models import Contract, SkillName, Source, StepId
from .runtime import execute, preflight, replay
from .safety import DEMO_URL, SkySkillError, start_url
from .vision import analyze
from .web import WebDriver, web_page

UI = Path(__file__).parent / "studio_ui"
ASSETS = {
    "index.html",
    "studio.js",
    "language.js",
    "style.css",
    "icons.svg",
    "mark.svg",
    "jakarta.woff2",
}
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; "
        "media-src 'self' blob:; img-src 'self' data: blob:; connect-src 'self'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class NewRecording(Contract):
    name: SkillName | None = None
    url: str | None = None
    window: str | None = Field(default=None, max_length=512)
    expected_id: str | None = Field(default=None, max_length=120)
    video: StrictBool = True
    auto_analyze: StrictBool = False


class LocalModel(Contract):
    model: str = Field(min_length=1, max_length=128)
    port: int = Field(default=8080, ge=1, le=65535)


class Run(Contract):
    revision: str
    apply: StrictBool
    inputs: dict[str, Any]
    approvals: set[StepId] = Field(default_factory=set)
    window: str | None = Field(default=None, max_length=512)


class Analysis(Contract):
    revision: str
    provider: Literal["rules", "local", "openai"]
    model: str | None = Field(default=None, max_length=128)
    port: int = Field(default=8080, ge=1, le=65535)
    share_frames: StrictBool = False
    frames: int = Field(default=3, ge=1, le=6)


class Recorder:
    def __init__(self, library: Library, local: LocalModel | None = None):
        self.library = library
        self.local = local
        self.analyzing = False
        self.warning = ""
        self.job: asyncio.Task[None] | None = None
        self.key: str | None = None
        self.current: Recording | None = None
        self.stop = asyncio.Event()
        self.error = ""

    @property
    def busy(self) -> bool:
        return self.job is not None and not self.job.done()

    def status(self) -> dict[str, Any]:
        state = "idle"
        if self.busy:
            state = "starting"
            if self.current:
                state = "paused" if self.current.paused else "recording"
            if self.stop.is_set():
                state = "saving"
            if self.analyzing:
                state = "analyzing"
        elif self.key:
            state = "error" if self.error else "ready"
        return {
            "id": self.key,
            "state": state,
            "error": self.error,
            "warning": self.warning,
            "elapsed": self.current.elapsed if self.current else 0,
            "count": len(self.current.events) if self.current else 0,
        }

    def start(self, options: NewRecording) -> None:
        if self.busy:
            raise SkySkillError("Finish the active recording first.")
        if options.auto_analyze and (not self.local or not options.video):
            raise SkySkillError("Automatic analysis requires video and a configured local model.")
        if options.window is not None:
            if sys.platform != "win32" or not options.window.strip() or options.url:
                raise SkySkillError("Supply one exact Windows window title.")
        else:
            try:
                start_url(options.url or DEMO_URL)
            except ValueError:
                raise SkySkillError(
                    "Use a clean HTTPS or loopback URL without any query or fragment."
                ) from None
        self.key = uuid4().hex
        self.error = ""
        self.warning = ""
        self.stop = asyncio.Event()
        self.job = asyncio.create_task(self._record(self.key, options))

    def _native_stop(self, recording: Recording) -> bool:
        self.current = recording
        return self.stop.is_set()

    async def _record(self, key: str, options: NewRecording) -> None:
        folder = self.library.recording(key)
        try:
            if options.window:
                from .native import record_window

                await record_window(
                    folder,
                    options.window,
                    video=options.video,
                    expected_id=options.expected_id,
                    stop_requested=self._native_stop,
                )
            else:
                surface = Source(kind="web", url=start_url(options.url or DEMO_URL))
                async with web_page(surface, headed=True) as page:
                    cap = WebCapture(page, surface, folder, video=options.video)
                    try:
                        await cap.start()
                        self.current = cap.recording
                        while not self.stop.is_set() and not cap.stop.is_set():
                            await asyncio.sleep(0.12)
                        self.stop.set()
                        await cap.finish()
                    finally:
                        await cap.abort()
            draft = self.library.compile(key, options.name)
            if options.auto_analyze and self.local:
                self.analyzing = True
                try:
                    annotated = await asyncio.to_thread(
                        analyze,
                        folder,
                        draft.name,
                        provider="local",
                        model=self.local.model,
                        port=self.local.port,
                        frame_limit=2,
                    )
                    # Do not replace edits made in another tab during inference.
                    self.library.load(key, fingerprint(draft))
                    self.library.save(key, annotated, draft)
                except SkySkillError as exc:
                    self.warning = str(exc)
                except Exception:
                    self.warning = "Local vision failed. The original draft was preserved."
                finally:
                    self.analyzing = False
        except SkySkillError as exc:
            self.error = str(exc)
        except Exception:
            self.error = (
                "Could not capture this surface. Check the browser or Windows setup and try again."
            )
        finally:
            self.current = None


async def body(request: Request) -> dict[str, Any]:
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        raise SkySkillError("Expected a JSON request.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 1_000_000:
            raise SkySkillError("Request too large.")
    return parse_object(bytes(data))


def create_app(root: Path, token: str, host: str, *, local: LocalModel | None = None) -> Starlette:
    if len(token) < 24:
        raise ValueError("A session secret is required.")
    library = Library(root)
    recorder = Recorder(library, local)
    work = asyncio.Lock()

    async def asset(request: Request) -> Response:
        name = request.path_params.get("name", "index.html")
        if name not in ASSETS:
            return Response(status_code=404)
        return FileResponse(UI / name)

    async def catalogue(_: Request) -> Response:
        from importlib.util import find_spec

        return JSONResponse(
            {
                "items": library.items(),
                "version": __version__,
                "windows": sys.platform == "win32" and find_spec("pywinauto") is not None,
                "openai": bool(os.environ.get("OPENAI_API_KEY")),
                "local": local.model_dump() if local else None,
                "recording": recorder.status(),
            }
        )

    async def record(request: Request) -> Response:
        if request.method == "POST":
            data = await body(request)
            if "finish" in data:
                if not recorder.busy or recorder.analyzing or data["finish"] != recorder.key:
                    raise SkySkillError("No matching active recording.")
                recorder.stop.set()
            else:
                if work.locked():
                    raise SkySkillError("A run or analysis is active.")
                recorder.start(NewRecording.model_validate(data))
        return JSONResponse(recorder.status())

    async def detail(request: Request) -> Response:
        return JSONResponse(library.detail(request.path_params["key"]))

    async def media(request: Request) -> Response:
        key = request.path_params["key"]
        recording = library.recording(key)
        trace = load_trace(recording)
        ref = request.path_params["ref"]
        if ref == "video" and trace.video:
            path, mime = recording / trace.video, "video/webm"
        elif ref.isdecimal() and len(ref) < 6 and int(ref) < len(trace.frames):
            path, mime = recording / trace.frames[int(ref)].file, "image/jpeg"
        else:
            return Response(status_code=404)
        if path.is_symlink() or path.resolve() != path or not path.is_file():
            raise SkySkillError("Recording media is unavailable.")
        return FileResponse(path, media_type=mime)

    async def export(request: Request) -> Response:
        plan = library.load(request.path_params["key"], request.query_params.get("revision", ""))
        return Response(
            archive(plan),
            media_type="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{plan.name}.zip"'},
        )

    async def change(request: Request) -> Response:
        key = request.path_params["key"]
        action = request.path_params["action"]
        data = await body(request)
        if action == "edit":
            library.edit(key, Changes.model_validate(data))
        elif action == "undo":
            library.undo(key, data.get("revision", ""))
        elif action in {"run", "analyze"}:
            if work.locked() or recorder.busy:
                raise SkySkillError("Finish the current task before starting another.")
            async with work:
                if action == "run":
                    job = Run.model_validate(data)
                    if not job.apply:
                        raise SkySkillError("Explicit execution required.")
                    plan = library.load(key, job.revision)
                    if plan.source.is_demo:
                        bound = preflight(plan, job.inputs, job.approvals)
                        async with web_page(plan.source) as page:
                            await page.goto(plan.source.url or "")
                            report = await execute(plan, bound, WebDriver(page, plan.source))
                            result = report.model_dump(exclude_none=True)
                            if report.ok and await page.get_by_role("status").count() == 1:
                                result["output"] = await page.get_by_role("status").inner_text()
                    else:
                        report = await replay(
                            plan, job.inputs, job.approvals, headed=True, window=job.window
                        )
                        result = report.model_dump(exclude_none=True)
                    return JSONResponse(result)
                options = Analysis.model_validate(data)
                if options.provider == "local" and local and options.port != local.port:
                    raise SkySkillError("Use the configured local model port.")
                old = library.load(key, options.revision)
                draft = await asyncio.to_thread(
                    analyze,
                    library.recording(key),
                    old.name,
                    provider=options.provider,
                    model=options.model,
                    port=options.port,
                    share_frames=options.share_frames,
                    frame_limit=options.frames,
                )
                library.load(key, options.revision)
                # Preserve an explicit outcome check when the same observation still backs it.
                previous = {step.id: step for step in old.steps}
                new_params = {step.evidence: step.param for step in draft.steps if step.param}
                old_evidence = {step.param: step.evidence for step in old.steps if step.param}
                checks = {}
                for step in draft.steps:
                    observed = previous.get(step.id)
                    if observed and observed.contains and observed.evidence == step.evidence:
                        checks[step.id] = new_params.get(old_evidence[observed.contains])
                if checks:
                    from .learn import revise

                    draft = revise(draft, verify=checks)
                library.save(key, draft, old)
        else:
            return Response(status_code=404)
        return JSONResponse(library.detail(key))

    @asynccontextmanager
    async def lifetime(app: Starlette) -> AsyncIterator[None]:
        yield
        recorder.stop.set()
        if recorder.job:
            await recorder.job

    app = Starlette(
        routes=[
            Route("/", asset),
            Route("/api/library", catalogue),
            Route("/api/record", record, methods=["GET", "POST"]),
            Route("/api/skills/{key}", detail),
            Route("/api/skills/{key}/media/{ref}", media),
            Route("/api/skills/{key}/export", export),
            Route("/api/skills/{key}/{action}", change, methods=["POST"]),
            Route("/{name}", asset),
        ],
        lifespan=lifetime,
    )

    async def protect(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        origin = request.headers.get("origin")
        deny = request.headers.get("host") != host or (
            origin is not None and origin != "http://" + host
        )
        if request.url.path.startswith("/api/"):
            supplied = request.headers.get("x-skyskill-token", "").encode()
            deny = deny or not secrets.compare_digest(supplied, token.encode())
        if deny:
            response: Response = JSONResponse(
                {"error": "Open the private Studio link printed in your terminal."}, status_code=403
            )
        else:
            try:
                response = await call_next(request)
            except SkySkillError as exc:
                response = JSONResponse({"error": str(exc)}, status_code=400)
            except (ValidationError, ValueError, TypeError):
                response = JSONResponse(
                    {"error": "Check the fields, identifiers and parameter types."}, status_code=422
                )
            except Exception:
                response = JSONResponse(
                    {"error": "Unable to complete this task. Check the recording and local setup."},
                    status_code=500,
                )
        response.headers.update(HEADERS)
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=protect)
    return app


def serve(
    root: Path, port: int = 0, open_browser: bool = True, *, local: LocalModel | None = None
) -> None:
    if not 0 <= port <= 65535:
        raise SkySkillError("Choose a valid port.")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", port))
        host = f"127.0.0.1:{sock.getsockname()[1]}"
        token = secrets.token_urlsafe(32)
        app = create_app(root, token, host, local=local)
        link = f"http://{host}/#{token}"
        print("SkySkill Studio • private local link (keep it on this device)", flush=True)
        print(link, flush=True)
        if open_browser:
            threading.Timer(0.6, webbrowser.open_new_tab, args=(link,)).start()
        config = uvicorn.Config(app, log_level="warning", access_log=False, proxy_headers=False)
        uvicorn.Server(config).run(sockets=[sock])
