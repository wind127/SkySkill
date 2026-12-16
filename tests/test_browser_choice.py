"""In a new Windows install, prefer an isolated Edge session to a browser download."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from playwright.async_api import Error

from skyskill import web


@pytest.mark.parametrize(
    "windows, installed, opt_out, expected",
    [
        (True, False, False, "msedge"),
        (True, False, True, "chromium"),
        (True, True, False, "chromium"),
        (False, False, False, "chromium"),
    ],
)
async def test_browser_selection(monkeypatch, tmp_path, windows, installed, opt_out, expected):
    monkeypatch.setattr(web, "WINDOWS", windows)
    monkeypatch.setenv("SKYSKILL_BROWSER", "chromium" if opt_out else "")
    binary = tmp_path / "chromium"
    if installed:
        binary.touch()
    launch = AsyncMock()
    pw = SimpleNamespace(chromium=SimpleNamespace(executable_path=str(binary), launch=launch))
    browser, channel = await web.launch_browser(pw, headed=False)
    assert browser is launch.return_value and channel == expected
    if expected == "msedge":
        launch.assert_awaited_once_with(channel="msedge", headless=True)
    else:
        launch.assert_awaited_once_with(headless=True)


async def test_unavailable_edge_falls_back_before_any_actions(monkeypatch, tmp_path):
    monkeypatch.setattr(web, "WINDOWS", True)
    monkeypatch.delenv("SKYSKILL_BROWSER", raising=False)
    edge_missing = Error("Not installed")
    launch = AsyncMock(side_effect=[edge_missing, "fresh"])
    pw = SimpleNamespace(
        chromium=SimpleNamespace(executable_path=str(tmp_path / "absent"), launch=launch)
    )
    assert await web.launch_browser(pw, headed=True) == ("fresh", "chromium")
    assert [call.kwargs for call in launch.await_args_list] == [
        {"channel": "msedge", "headless": False},
        {"headless": False},
    ]


async def test_full_chromium_can_also_replay_without_the_separate_shell(tmp_path):
    binary = tmp_path / "chromium"
    binary.touch()
    launch = AsyncMock(side_effect=[Error("no headless shell"), "full"])
    pw = SimpleNamespace(chromium=SimpleNamespace(executable_path=str(binary), launch=launch))
    assert await web.launch_browser(pw, headed=False) == ("full", "chromium")
    assert [call.kwargs for call in launch.await_args_list] == [
        {"headless": True},
        {"headless": True, "channel": "chromium"},
    ]
