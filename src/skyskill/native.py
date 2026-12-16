"""Microsoft UI Automation for one explicitly named window. No keyboard hooks."""

from __future__ import annotations

import asyncio
import ctypes
import queue
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import Any, ClassVar

from PIL import Image, ImageDraw, ImageStat

from .inputs import Bindings
from .media import FPS, Recording
from .models import Event, Source, Step, Target, Trace, Workflow
from .runtime import Report, execute
from .safety import SkySkillError, clean_label, credential

if sys.platform == "win32":
    from ctypes import windll
else:
    windll: Any = None


def _windows() -> None:
    if sys.platform != "win32":
        raise SkySkillError("This surface requires Windows with the SkySkill windows extra.")
    try:
        import pywinauto  # noqa: F401
    except ImportError:
        raise SkySkillError("Install the SkySkill windows extra for native applications.") from None


def _exact_handle(title: str) -> int:
    _windows()
    import win32gui

    if not title or not title.strip() or len(title) > 512 or "\0" in title:
        raise SkySkillError("Specify a non-empty, exact window title.")
    first = win32gui.FindWindowEx(0, 0, None, title)
    if not first or win32gui.GetWindowText(first) != title or not win32gui.IsWindowVisible(first):
        raise SkySkillError("No visible window matches the exact title.")
    if win32gui.FindWindowEx(0, first, None, title):
        raise SkySkillError("This window title is ambiguous.")
    return first


def _executable(handle: int) -> str:
    import win32api
    import win32con
    import win32process

    _, pid = win32process.GetWindowThreadProcessId(handle)
    from ctypes import wintypes

    query = windll.kernel32.QueryFullProcessImageNameW
    query.argtypes = (
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    query.restype = wintypes.BOOL
    size = wintypes.DWORD(32768)
    text = ctypes.create_unicode_buffer(size.value)
    process = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    try:
        if not query(int(process), 0, text, ctypes.byref(size)):
            raise SkySkillError("Unable to verify the selected window's process.")
        return Path(text.value).name
    finally:
        process.Close()


def _pattern(element: Any, name: str) -> Any:
    from pywinauto.uia_defines import get_elem_interface

    return get_elem_interface(element, name)


@contextmanager
def _target_dpi(handle: int) -> Iterator[None]:
    """A legacy app prints in logical pixels. Query masks in the same coordinate space."""
    from ctypes import wintypes

    user = windll.user32
    get_context = user.GetWindowDpiAwarenessContext
    get_context.argtypes = [wintypes.HWND]
    get_context.restype = ctypes.c_void_p
    switch = user.SetThreadDpiAwarenessContext
    switch.argtypes = [ctypes.c_void_p]
    switch.restype = ctypes.c_void_p
    old = switch(get_context(handle))
    if not old:
        raise SkySkillError("Cannot align the window and privacy masks. Use --events-only.")
    try:
        yield
    finally:
        switch(old)


class Window:
    """Hold the original handle and process identity for the whole operation."""

    def __init__(self, title: str, expected_app: str | None = None):
        self.handle = _exact_handle(title)
        self.app = _executable(self.handle)
        if expected_app and self.app.casefold() != expected_app.casefold():
            raise SkySkillError("Selected executable differs from the demonstrated app.")
        from pywinauto.uia_defines import IUIA

        adapter = IUIA()
        self.uia = adapter.iuia
        self.ids = adapter.UIA_dll
        self.types = adapter.known_control_type_ids
        self.root = self.uia.ElementFromHandle(self.handle)
        self.pid = self.root.CurrentProcessId

    def available(self) -> bool:
        import win32gui
        import win32process

        return (
            bool(win32gui.IsWindow(self.handle))
            and bool(win32gui.IsWindowVisible(self.handle))
            and not win32gui.IsIconic(self.handle)
            and win32process.GetWindowThreadProcessId(self.handle)[1] == self.pid
        )

    def elements(self) -> list[Any]:
        ids = self.ids
        tree = self.root.FindAll(ids.TreeScope_Descendants, self.uia.CreateTrueCondition())
        if tree.Length > 1200:
            raise SkySkillError("The window has too many controls for reliable inspection.")
        return [tree.GetElement(i) for i in range(tree.Length)]

    def describe(self, element: Any) -> Target | None:
        if element.CurrentProcessId != self.pid or element.CurrentIsPassword:
            return None
        role = self.types.get(element.CurrentControlType, "")
        uid = clean_label(element.CurrentAutomationId)
        # Text/Document names can contain current values. Only read the associated label.
        label, name = "", ""
        if role in {"Edit", "Document", "ComboBox"}:
            related = element.CurrentLabeledBy
            if related and self.types.get(related.CurrentControlType) == "Text":
                label = clean_label(related.CurrentName)
            elif role == "Edit":
                previous = self.uia.ControlViewWalker.GetPreviousSiblingElement(element)
                if previous and self.types.get(previous.CurrentControlType) == "Text":
                    left, field = (
                        previous.CurrentBoundingRectangle,
                        element.CurrentBoundingRectangle,
                    )
                    if left.right <= field.left and abs(left.top - field.top) < 12:
                        label = clean_label(previous.CurrentName)
        elif role in {"Button", "CheckBox", "RadioButton", "Hyperlink", "MenuItem", "TabItem"}:
            name = clean_label(element.CurrentName)
        target = Target(role=role, name=name, label=label, automation_id=uid)
        return None if credential(target.evidence) or not target.addressable else target

    def find(self, target: Target) -> Any | None:
        if not self.available():
            raise SkySkillError("The selected window closed or was minimized.")
        found = []
        for element in self.elements():
            if target.automation_id and element.CurrentAutomationId != target.automation_id:
                continue
            current = self.describe(element)
            if current is None or current.role != target.role:
                continue
            if target.name and current.name != target.name:
                continue
            if target.label and current.label != target.label:
                continue
            if not target.automation_id and not target.name and not target.label:
                continue
            found.append(element)
        if len(found) > 1:
            raise SkySkillError("Several native controls match. Stopping before input.")
        return found[0] if found else None

    def snapshot(self) -> Image.Image:
        """Print only this window's client area; never fall back to a desktop screenshot."""
        with _target_dpi(self.handle):
            return self._print_client()

    def _print_client(self) -> Image.Image:
        import struct

        import win32gui

        if not self.available():
            raise SkySkillError("Restore the selected window before recording.")
        handle = self.handle
        _, _, w, h = win32gui.GetClientRect(handle)
        if not 1 <= w <= 8192 or not 1 <= h <= 8192 or w * h > 24_000_000:
            raise SkySkillError("The selected window is empty or too large.")
        with ExitStack() as stack:
            dc = win32gui.GetDC(handle)
            stack.callback(win32gui.ReleaseDC, handle, dc)
            from ctypes import wintypes

            buffer = win32gui.CreateCompatibleDC(dc)
            stack.callback(win32gui.DeleteDC, buffer)
            create_bitmap = windll.gdi32.CreateDIBSection
            create_bitmap.restype = wintypes.HBITMAP
            create_bitmap.argtypes = (
                wintypes.HDC,
                ctypes.c_void_p,
                wintypes.UINT,
                ctypes.POINTER(ctypes.c_void_p),
                wintypes.HANDLE,
                wintypes.DWORD,
            )
            header = struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
            pixels = ctypes.c_void_p()
            bitmap = create_bitmap(dc, header, 0, ctypes.byref(pixels), None, 0)
            if not bitmap or not pixels.value:
                raise SkySkillError("Could not allocate a native screen frame.")
            stack.callback(win32gui.DeleteObject, bitmap)
            old = win32gui.SelectObject(buffer, bitmap)
            stack.callback(win32gui.SelectObject, buffer, old)

            print_window = windll.user32.PrintWindow
            print_window.argtypes = (wintypes.HWND, wintypes.HDC, wintypes.UINT)
            print_window.restype = wintypes.BOOL
            before = self._private_boxes()
            # An application can repaint between UIA updates, briefly returning
            # an empty frame. Both variants of PrintWindow request client pixels only.
            for attempt, flags in enumerate((3, 1, 3)):
                if attempt:
                    time.sleep(0.045)
                if not self.available():
                    raise SkySkillError("The selected window closed or was minimized.")
                ctypes.memset(pixels, 0, w * h * 4)
                if not print_window(handle, buffer, flags) or not windll.gdi32.GdiFlush():
                    continue
                image = Image.frombytes(
                    "RGB", (w, h), ctypes.string_at(pixels, w * h * 4), "raw", "BGRX"
                )
                if max(ImageStat.Stat(image.resize((32, 32))).stddev) >= 1.0:
                    break
            else:
                raise SkySkillError("No usable client image was returned. Use --events-only.")
        if win32gui.GetClientRect(handle) != (0, 0, w, h):
            raise SkySkillError("Window size changed during capture. Keep the size fixed.")
        draw = ImageDraw.Draw(image)
        for box in before | self._private_boxes():
            draw.rectangle(box, fill="#bdc9d4")
        return image

    def _private_boxes(self) -> set[tuple[int, int, int, int]]:
        import win32gui

        ox, oy = win32gui.ClientToScreen(self.handle, (0, 0))
        boxes = set()
        for element in self.elements():
            if element.CurrentIsPassword or self.types.get(element.CurrentControlType) in {
                "Edit",
                "Document",
                "ComboBox",
            }:
                rect = element.CurrentBoundingRectangle
                if not element.CurrentIsOffscreen and (
                    rect.right <= rect.left or rect.bottom <= rect.top
                ):
                    raise SkySkillError(
                        "An editable field has no reliable bounds. Use --events-only."
                    )
                boxes.add(
                    (
                        rect.left - ox - 3,
                        rect.top - oy - 3,
                        rect.right - ox + 3,
                        rect.bottom - oy + 3,
                    )
                )
        return boxes


class NativeEvents:
    """Subscribe only to invoke, toggle, and edit signals under a single UIA root."""

    def __init__(self, window: Window):
        import comtypes

        self.window = window
        ids, uia, root = window.ids, window.uia, window.root
        self.pending: queue.Queue[tuple[str, Target]] = queue.Queue(maxsize=5000)
        self.closed = False
        self.paused = False
        self._stack = ExitStack()

        def observe(sender: Any, operation: str) -> None:
            if self.closed or self.paused:
                return
            try:
                role = window.types.get(sender.CurrentControlType)
                if operation == "fill" and role not in {"Edit", "Document"}:
                    return
                if operation == "toggle" and role != "CheckBox":
                    return
                if operation == "click" and role == "CheckBox":
                    return
                target = window.describe(sender)
                item = (operation, target) if target else ("review", Target())
                self.pending.put_nowait(item)
            except Exception:
                if not self.pending.full():
                    self.pending.put_nowait(("review", Target()))

        class Signal(comtypes.COMObject):
            _com_interfaces_: ClassVar = [ids.IUIAutomationEventHandler]

            def HandleAutomationEvent(self, sender, eventId):
                observe(sender, "click" if eventId == ids.UIA_Invoke_InvokedEventId else "fill")
                return 0

        class Change(comtypes.COMObject):
            _com_interfaces_: ClassVar = [ids.IUIAutomationPropertyChangedEventHandler]

            def HandlePropertyChangedEvent(self, sender, propertyId, newValue):
                # Do not inspect newValue. The parameter is supplied only at replay.
                observe(
                    sender,
                    "toggle" if propertyId == ids.UIA_ToggleToggleStatePropertyId else "fill",
                )
                return 0

        self.signal = Signal()
        self.change = Change()
        with ExitStack() as cleanup:
            for code in (ids.UIA_Invoke_InvokedEventId, ids.UIA_Text_TextChangedEventId):
                uia.AddAutomationEventHandler(code, root, ids.TreeScope_Subtree, None, self.signal)
                cleanup.callback(uia.RemoveAutomationEventHandler, code, root, self.signal)
            properties = (ctypes.c_int * 2)(
                ids.UIA_ValueValuePropertyId, ids.UIA_ToggleToggleStatePropertyId
            )
            uia.AddPropertyChangedEventHandlerNativeArray(
                root, ids.TreeScope_Subtree, None, self.change, properties, 2
            )
            cleanup.callback(uia.RemovePropertyChangedEventHandler, root, self.change)
            self._stack = cleanup.pop_all()

    def drain(self, rec: Recording) -> None:
        while not self.pending.empty():
            op, target = self.pending.get_nowait()
            rec.add(Event.model_validate({"t": rec.elapsed, "op": op, "target": target}))

    def close(self) -> None:
        self.closed = True
        self._stack.close()


class NativeDriver:
    def __init__(self, window: Window, timeout_ms: int, *, result_step: str | None = None):
        self.window = window
        self.timeout_ms = timeout_ms
        self.result_step = result_step
        self.result_text: str | None = None

    async def perform(self, step: Step, params: Bindings) -> str:
        until = time.monotonic() + self.timeout_ms / 1000
        while True:
            element = self.window.find(step.target)
            if element and element.CurrentIsEnabled and not element.CurrentIsOffscreen:
                break
            if time.monotonic() >= until:
                raise SkySkillError("Missing, hidden or disabled native control.")
            await asyncio.sleep(0.1)
        if element.CurrentIsPassword:
            raise SkySkillError("Private native field.")
        if step.op == "click":
            _pattern(element, "Invoke").Invoke()
        elif step.op == "toggle" and step.param:
            toggle = _pattern(element, "Toggle")
            state = toggle.CurrentToggleState
            if state not in (0, 1):
                raise SkySkillError("Unable to set an indeterminate native checkbox.")
            if bool(state) != params[step.param]:
                toggle.Toggle()
            if toggle.CurrentToggleState != int(params[step.param]):
                raise SkySkillError("Toggle state did not match.")
        elif step.op == "fill" and step.param and step.target.role in {"Edit", "Document"}:
            entry = _pattern(element, "Value")
            text = str(params[step.param])
            entry.SetValue(text)
            while entry.CurrentValue.replace("\r\n", "\n") != text.replace("\r\n", "\n"):
                if time.monotonic() >= until:
                    raise SkySkillError("The native field did not retain the requested value.")
                await asyncio.sleep(0.05)
        elif step.op == "verify":
            while element.CurrentIsOffscreen or (
                step.contains and str(params[step.contains]) not in element.CurrentName
            ):
                if time.monotonic() >= until:
                    raise SkySkillError("Native result did not match.")
                await asyncio.sleep(0.1)
            if step.id == self.result_step and step.target.role == "Text":
                self.result_text = clean_label(element.CurrentName, 1000) or None
        else:
            raise SkySkillError("Unsupported native operation.")
        return "automation_id" if step.target.automation_id else "accessible_name"


async def native_replay(
    workflow: Workflow,
    params: Bindings,
    title: str,
    timeout_ms: int,
    *,
    include_result: bool = False,
) -> Report:
    surface = Window(title, workflow.source.app)
    return await execute(
        workflow,
        params,
        NativeDriver(
            surface, timeout_ms, result_step=workflow.steps[-1].id if include_result else None
        ),
    )


class NativeCapture:
    """A bounded session, shared by the desktop toolbar and integration tests."""

    def __init__(self, directory: Path, title: str, *, video: bool = True):
        self.window = Window(title)
        image = self.window.snapshot() if video else None
        width, height = image.size if image else (1280, 800)
        factor = min(1280 / width, 800 / height, 1)
        self.recording = Recording(
            directory,
            Source(kind="windows", app=self.window.app),
            max(2, round(width * factor / 2) * 2),
            max(2, round(height * factor / 2) * 2),
            video=video,
        )
        self.last_frame = 0.0
        try:
            if image:
                self.recording.sample(image)
            self.events = NativeEvents(self.window)
        except BaseException:
            self.recording.close()
            raise

    def pause(self, paused: bool) -> None:
        self.events.paused = paused
        self.events.drain(self.recording)
        self.recording.pause(paused)

    def tick(self) -> bool:
        rec = self.recording
        self.events.drain(rec)
        if rec.full or not self.window.available():
            if not rec.full:
                rec.pause(False)
                rec.add(Event(t=rec.elapsed, op="review", reason="Window closed or minimized"))
            return False
        if not rec.paused and rec.video and time.monotonic() - self.last_frame >= 1 / FPS:
            rec.sample(self.window.snapshot())
            self.last_frame = time.monotonic()
        return True

    def finish(self, expected_id: str | None = None) -> Trace:
        rec = self.recording
        self.events.close()
        try:
            self.events.drain(rec)
            if rec.events and not rec.paused and self.window.available():
                if expected_id:
                    targets = [
                        self.window.describe(el)
                        for el in self.window.elements()
                        if el.CurrentAutomationId == expected_id and not el.CurrentIsOffscreen
                    ]
                    if len(targets) != 1 or not targets[0]:
                        raise SkySkillError(
                            "Expected result must identify one visible, non-private control."
                        )
                    rec.add(Event(t=rec.elapsed, op="verify", target=targets[0]))
                if rec.video:
                    rec.sample(self.window.snapshot(), final=True)
            return rec.finish()
        finally:
            rec.close()

    def close(self) -> None:
        self.events.close()
        self.recording.close()


async def record_window(
    directory: Path,
    title: str,
    *,
    video: bool = True,
    expected_id: str | None = None,
    stop_requested: Callable[[Recording], bool] | None = None,
) -> Trace:
    """Show a persistent, explicit pause/finish control while the window is recorded."""
    _windows()
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        raise SkySkillError("Native recording requires Python with Tk installed.") from None
    toolbar = tk.Tk()
    toolbar.title("SkySkill · Record window")
    toolbar.attributes("-topmost", True)
    toolbar.resizable(False, False)
    toolbar.geometry("+30+50")
    done = False
    capture: NativeCapture | None = None

    def stop() -> None:
        nonlocal done
        done = True

    def toggle() -> None:
        if capture:
            capture.pause(not capture.recording.paused)
            pause.configure(text="Resume" if capture.recording.paused else "Pause")

    toolbar.protocol("WM_DELETE_WINDOW", stop)
    label = ttk.Label(toolbar, text="Preparing window…", padding=12)
    label.pack(side="left")
    pause = ttk.Button(toolbar, text="Pause", command=toggle)
    pause.pack(side="left")
    ttk.Button(toolbar, text="Finish", command=stop).pack(side="left", padx=10, pady=10)
    try:
        toolbar.update()
        capture = NativeCapture(directory, title, video=video)
        while not done and capture.tick():
            rec = capture.recording
            if stop_requested and stop_requested(rec):
                break
            state = "Paused" if rec.paused else "Recording"
            label.configure(
                text=f"{state} · {capture.window.app} · {len(rec.events)} events · {rec.elapsed // 1000}s"
            )
            toolbar.update()
            await asyncio.sleep(0.055)
        return capture.finish(expected_id)
    finally:
        if capture:
            capture.close()
        toolbar.destroy()
