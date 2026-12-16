"""The prompt, double-click launcher and terminal all share a real readiness test."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from skyskill import cli, studio


@pytest.mark.browser
def test_installer_verifies_the_bundled_skill_even_with_no_user_library(tmp_path, capsys):
    data = tmp_path / "No local data"
    assert cli.main(["start", "--check", "--data", str(data)]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["status"] == "ready" and info["demo"] == "verified"
    assert info["result"] == "Brief ready Spring notebook · Kyoto · No map"
    assert not data.exists()


def test_first_launch_installs_just_chromium_then_opens_studio(monkeypatch, tmp_path):
    import subprocess

    health = AsyncMock(side_effect=[{"status": "needs-browser"}, {"status": "ready"}])
    install = Mock(return_value=SimpleNamespace(returncode=0))
    serve = Mock()
    monkeypatch.setattr(cli, "doctor", health)
    monkeypatch.setattr(subprocess, "run", install)
    monkeypatch.setattr(studio, "serve", serve)
    assert cli.main(["start", "--no-open", "--data", str(tmp_path)]) == 0
    assert health.await_count == 2
    install.assert_called_once()
    assert install.call_args.args[0] == [
        sys.executable,
        "-I",
        "-m",
        "playwright",
        "install",
        "--no-shell",
        "chromium",
    ]
    assert install.call_args.kwargs["env"]["PLAYWRIGHT_SKIP_BROWSER_GC"] == "1"
    serve.assert_called_once_with(tmp_path, 0, False, local=None)


@pytest.mark.parametrize("exit_code", [0, 1])
def test_failed_setup_stops_without_starting_or_elevating(monkeypatch, capsys, exit_code):
    import subprocess

    install = Mock(return_value=SimpleNamespace(returncode=exit_code))
    serve = Mock()
    monkeypatch.setattr(cli, "doctor", AsyncMock(return_value={"status": "needs-browser"}))
    monkeypatch.setattr(subprocess, "run", install)
    monkeypatch.setattr(studio, "serve", serve)
    assert cli.main(["start", "--check"]) != 0
    assert "Chromium" in capsys.readouterr().err
    install.assert_called_once()
    serve.assert_not_called()


@pytest.mark.parametrize("status, result", [("verified", "Wrong trip"), ("failed", None)])
def test_verification_checks_the_actual_result_before_serving(monkeypatch, capsys, status, result):
    serve = Mock()
    monkeypatch.setattr(cli, "doctor", AsyncMock(return_value={"status": "ready"}))
    report = SimpleNamespace(status=status, result_text=result)
    monkeypatch.setattr(cli, "replay", AsyncMock(return_value=report))
    monkeypatch.setattr(studio, "serve", serve)
    assert cli.main(["start", "--verify"]) != 0
    captured = capsys.readouterr()
    assert "demo" in captured.err and "Wrong trip" not in captured.err
    serve.assert_not_called()


def test_verified_launch_with_existing_browser_needs_no_installer(monkeypatch, capsys):
    import subprocess

    serve, install = Mock(), Mock()
    report = SimpleNamespace(
        status="verified", result_text="Brief ready Spring notebook · Kyoto · No map"
    )
    monkeypatch.setattr(cli, "doctor", AsyncMock(return_value={"status": "ready"}))
    monkeypatch.setattr(cli, "replay", AsyncMock(return_value=report))
    monkeypatch.setattr(studio, "serve", serve)
    monkeypatch.setattr(subprocess, "run", install)
    assert cli.main(["start", "--verify"]) == 0
    assert "verified" in capsys.readouterr().out
    install.assert_not_called()
    serve.assert_called_once_with(Path.home() / ".skyskill" / "studio", 0, True, local=None)
