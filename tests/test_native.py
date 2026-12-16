"""Exercise real UIA signals against an isolated, non-activating Win32 process."""

import asyncio
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from skyskill.learn import learn, revise
from skyskill.native import NativeCapture, Window, _pattern
from skyskill.runtime import replay
from skyskill.safety import SkySkillError

pytestmark = [
    pytest.mark.native,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows UIA only"),
]


@pytest.fixture
def title():
    pytest.importorskip("pywinauto")
    import win32con
    import win32gui

    label = "SkySkill native " + uuid.uuid4().hex
    process = subprocess.Popen(
        [sys.executable, str(Path(__file__).with_name("native_fixture.py")), label],
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout.readline().strip() == "ready"
        yield label
    finally:
        handle = win32gui.FindWindow(None, label)
        if handle:
            win32gui.PostMessage(handle, win32con.WM_CLOSE, 0, 0)
        try:
            process.wait(4)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(4)


async def test_capture_and_replay(title, tmp_path):
    await asyncio.sleep(0.35)
    cap = NativeCapture(tmp_path / "capture", title)
    try:
        controls = {e.CurrentAutomationId: e for e in cap.window.elements()}
        assert cap.window.describe(controls["106"]) is None
        _pattern(controls["102"], "Value").SetValue("Sensitive demo")
        await asyncio.sleep(0.3)
        assert cap.tick()
        image = cap.window.snapshot()
        # Check the near and far edges. A DPI mismatch can expose the first characters.
        for x, y in [(136, 22), (430, 42), (137, 220), (340, 230)]:
            assert image.getpixel((x, y)) == (189, 201, 212)
        _pattern(controls["103"], "Toggle").Toggle()
        await asyncio.sleep(0.35)
        assert cap.tick()
        _pattern(controls["104"], "Invoke").Invoke()
        await asyncio.sleep(0.55)
        assert controls["105"].CurrentName == "Ready Sensitive demo 1"
        trace = cap.finish("105")
    finally:
        cap.close()
    assert "Sensitive demo" not in trace.model_dump_json()
    assert title not in trace.model_dump_json()
    assert len(trace.frames) >= 2
    workflow = learn(trace, "native-preview")
    assert [s.op for s in workflow.steps] == ["fill", "toggle", "click", "verify"]
    workflow = revise(workflow, verify={"s04": workflow.parameters[0].name})
    new = {workflow.parameters[0].name: "Changed input", workflow.parameters[1].name: False}
    report = await replay(workflow, new, set(workflow.approvals), window=title, include_result=True)
    assert report.status == "verified"
    assert controls["105"].CurrentName == "Ready Changed input 0"
    assert report.result_text == "Ready Changed input 0"


def test_native_identity(title):
    with pytest.raises(SkySkillError, match="executable"):
        Window(title, "wrong-app.exe")
    with pytest.raises(SkySkillError, match="exact"):
        Window(title + "not-this-one")


def test_native_discovery_hides_window_text_and_passwords(title, capsys):
    import json

    from skyskill.cli import main

    assert main(["controls", "--window", title]) == 0
    out = capsys.readouterr().out
    assert title not in out
    ids = {item.get("automation_id") for item in json.loads(out)["controls"]}
    assert "105" in ids and "106" not in ids
