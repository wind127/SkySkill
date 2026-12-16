"""Exercise the published setup paths, including an opt-in fresh source install."""

import hashlib
import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_starter_rejects_unverified_upstream_binary(tmp_path):
    pack = runpy.run_path(str(ROOT / "tools/windows_starter.py"))
    (tmp_path / pack["UV_NAME"]).write_bytes(b"not the pinned upstream build")
    with pytest.raises(ValueError, match="Unexpected uv"):
        pack["build_starter"](tmp_path, tmp_path)
    assert not (tmp_path / pack["STARTER"]).exists()


def test_starter_contains_only_launcher_and_runtime(tmp_path, monkeypatch):
    """Test the packager with local fixtures. No network or vendor binaries needed."""
    pack = runpy.run_path(str(ROOT / "tools/windows_starter.py"))
    with ZipFile(tmp_path / pack["UV_NAME"], "w") as upstream:
        upstream.writestr("uv.exe", b"fixture")
        upstream.writestr("unknown.dat", b"do not ship")
    for name in ("LICENSE-MIT", "LICENSE-APACHE"):
        (tmp_path / name).write_bytes(name.encode("ascii"))
    for name in pack["INPUTS"]:
        pack["INPUTS"][name] = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    wheel = b"example wheel"
    (tmp_path / pack["WHEEL"]).write_bytes(wheel)

    def fake_export(cmd, **kwargs):
        if cmd == ["uv", "--version"]:
            return "uv " + pack["UV"]
        assert cmd[:2] == ["uv", "export"]
        assert {"--locked", "--no-emit-project", "--all-extras", "--no-dev", "pylock.toml"} <= set(
            cmd
        )
        return b'name = "playwright"\nname = "pywinauto"\nhashes = { sha256 = "test" }\n'

    monkeypatch.setattr(subprocess, "check_output", fake_export)
    with ZipFile(pack["build_starter"](tmp_path, tmp_path)) as archive:
        entries = {name.removeprefix("SkySkill/") for name in archive.namelist()}
        assert {name for name in entries if "/" not in name} == {"Start-SkySkill.cmd"}
        assert all(name == "Start-SkySkill.cmd" or name.startswith("runtime/") for name in entries)
        assert "runtime/uv-LICENSE-MIT" in entries and "runtime/uv-LICENSE-APACHE" in entries
        assert "runtime/unknown.dat" not in entries
        assert archive.read("SkySkill/runtime/uv.exe") == b"fixture"
        assert archive.read("SkySkill/runtime/" + pack["WHEEL"]) == wheel
        lock = archive.read("SkySkill/runtime/pylock.toml").decode()
        assert pack["WHEEL"] in lock and hashlib.sha256(wheel).hexdigest() in lock
        launcher = archive.read("SkySkill/Start-SkySkill.cmd")
        assert b"\r\n" in launcher and b"--no-index --require-hashes" in launcher


@pytest.mark.browser
@pytest.mark.skipif(
    os.getenv("GITHUB_ACTIONS") != "true" and os.getenv("SKYSKILL_TEST_SETUP") != "1",
    reason="Fresh install needs network access. Use SKYSKILL_TEST_SETUP=1 or run in CI.",
)
def test_cold_source_launcher_and_offline_restart(tmp_path):
    checkout = tmp_path / "SkySkill 演示"
    checkout.mkdir()
    for filename in (
        "pyproject.toml",
        "uv.lock",
        "LICENSE",
        "README.md",
        "Start-SkySkill.cmd",
        "start.sh",
    ):
        shutil.copyfile(ROOT / filename, checkout / filename)
    shutil.copytree(ROOT / "src", checkout / "src", ignore=shutil.ignore_patterns("__pycache__"))
    cmd = (
        ["cmd.exe", "/d", "/c", "Start-SkySkill.cmd", "--check"]
        if sys.platform == "win32"
        else ["sh", "start.sh", "--check"]
    )
    assert not (checkout / ".venv-skyskill").exists()
    env = {**os.environ, "PYTHONUTF8": "1"}
    for restart in (False, True):
        if restart:
            env["UV_OFFLINE"] = "1"
            env["PIP_NO_INDEX"] = "1"
        run = subprocess.run(
            cmd,
            cwd=checkout,
            env=env,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=360,
        )
        assert run.returncode == 0, run.stderr[-1200:]
        assert (checkout / ".venv-skyskill/pyvenv.cfg").is_file()
        info = json.loads(run.stdout[run.stdout.index("{") :])
        assert info["status"] == "ready" and info["demo"] == "verified"
        assert info["result"] == "Brief ready Spring notebook · Kyoto · No map"
        assert info["mcp"] and (sys.platform != "win32" or info["windows"])
