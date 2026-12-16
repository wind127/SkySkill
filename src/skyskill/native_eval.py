"""Windows-only ground truth from a disposable, non-activating practice form."""

from __future__ import annotations

import asyncio
import contextlib
import queue
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from .bundle import render
from .learn import learn, revise
from .native import NativeCapture, Window, _pattern, _windows
from .runtime import preflight, replay
from .safety import SkySkillError


@contextlib.contextmanager
def fixture_window() -> Iterator[str]:
    """Only communicate with a fresh practice process bearing our unpredictable title."""
    _windows()
    import win32con
    import win32gui
    import win32process

    title = "SkySkill native " + uuid.uuid4().hex
    process = subprocess.Popen(
        [sys.executable, "-I", "-m", "skyskill.windows_practice", title],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    # Windows venv launchers may spawn the actual Python process with a different
    # PID. Have the newly created form attest its PID over the private pipe.
    ready: queue.Queue[bytes] = queue.Queue(maxsize=1)
    pipe = process.stdout
    assert pipe
    threading.Thread(target=lambda: ready.put(pipe.readline(32)), daemon=True).start()
    handle = 0
    owner = 0
    try:
        try:
            owner = int(ready.get(timeout=20))
        except (queue.Empty, ValueError):
            raise SkySkillError("The practice app did not start.") from None
        candidate = win32gui.FindWindow("SkySkillFixture", title)
        if not (
            candidate
            and win32gui.IsWindowVisible(candidate)
            and win32process.GetWindowThreadProcessId(candidate)[1] == owner
        ):
            raise SkySkillError("The practice app needs an interactive Windows desktop.")
        handle = candidate
        yield title
    finally:
        if handle and process.poll() is None:
            with contextlib.suppress(Exception):
                if win32process.GetWindowThreadProcessId(handle)[1] == owner:
                    win32gui.PostMessage(handle, win32con.WM_CLOSE, 0, 0)
        try:
            process.wait(4)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(4)
        pipe.close()


async def _wait(capture: NativeCapture, condition: Callable[[], bool]) -> None:
    limit = time.monotonic() + 5
    while capture.tick():
        if condition():
            return
        if time.monotonic() >= limit:
            break
        await asyncio.sleep(0.05)
    raise SkySkillError("Expected UI Automation event did not arrive in time.")


async def native_suite() -> dict[str, Any]:
    """Independently read the practice app's rendered output after replay."""
    checks: dict[str, bool] = {}
    with tempfile.TemporaryDirectory(prefix="skyskill-native-") as tmp, fixture_window() as title:
        await asyncio.sleep(0.25)
        session = NativeCapture(Path(tmp) / "practice", title)
        try:
            window = session.window
            controls = {el.CurrentAutomationId: el for el in window.elements()}
            checks["password-control-omitted"] = window.describe(controls["106"]) is None
            _pattern(controls["102"], "Value").SetValue("Synthetic sample")
            await _wait(session, lambda: any(e.op == "fill" for e in session.recording.events))
            image = window.snapshot()
            points = [(136, 22), (430, 42), (137, 220), (340, 230)]
            checks["mask-edges"] = all(image.getpixel(p) == (189, 201, 212) for p in points)
            _pattern(controls["103"], "Toggle").Toggle()
            await _wait(session, lambda: any(e.op == "toggle" for e in session.recording.events))
            _pattern(controls["104"], "Invoke").Invoke()
            await _wait(
                session,
                lambda: (
                    any(e.op == "click" for e in session.recording.events)
                    and controls["105"].CurrentName == "Ready Synthetic sample 1"
                ),
            )
            trace = session.finish("105")
        finally:
            session.close()
        plan = learn(trace, "preview-windows-trip")
        serialized = trace.model_dump_json().encode() + b"".join(render(plan).values())
        checks["no-title-or-input-in-metadata"] = (
            title.encode() not in serialized and b"Synthetic sample" not in serialized
        )
        checks["events-and-result"] = [s.op for s in plan.steps] == [
            "fill",
            "toggle",
            "click",
            "verify",
        ]
        checks["video-and-frames"] = bool(trace.video and trace.frames)
        checks["wrong-application-refused"] = False
        try:
            Window(title, expected_app="unrelated.exe")
        except SkySkillError:
            checks["wrong-application-refused"] = True
        checks["approval-required"] = False
        checks["new-input-result"] = False
        if checks["events-and-result"]:
            text, enabled = plan.parameters
            plan = revise(plan, verify={"s04": text.name})
            inputs = {text.name: "Second trip", enabled.name: False}
            try:
                preflight(plan, inputs, set())
            except SkySkillError:
                checks["approval-required"] = list(plan.approvals) == ["s03"]
            report = await replay(plan, inputs, {"s03"}, window=title)
            checks["new-input-result"] = (
                report.status == "verified" and controls["105"].CurrentName == "Ready Second trip 0"
            )
    return {"passed": sum(checks.values()), "total": len(checks), "checks": checks}
