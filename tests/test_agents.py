import json
import subprocess
import sys
from pathlib import Path

import pytest

from skyskill.agent import build_mcp
from skyskill.bundle import write_skill
from skyskill.cli import SAMPLE_INPUT, main
from skyskill.learn import learn, revise
from skyskill.models import Event, Target, Trace


@pytest.fixture
def practice(tmp_path, trace):
    observed = Trace(
        source=trace.source,
        duration_ms=4200,
        events=(
            *trace.events[:7],
            Event(t=3000, op="click", target=Target(role="button", name="Preview brief")),
            Event(t=3600, op="verify", target=Target(role="status")),
        ),
    )
    return write_skill(
        revise(learn(observed, "preview-brief"), verify={"s05": "trip_title"}), tmp_path
    )


def launch(skill: Path, *args):
    return subprocess.run(
        [sys.executable, "-I", str(skill / "scripts" / "run.py"), *args],
        input=json.dumps(SAMPLE_INPUT),
        capture_output=True,
        encoding="utf-8",
        cwd=skill.parent,
        timeout=45,
    )


def test_independent_preview(practice):
    proc = launch(practice)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["status"] == "preview"
    assert "Spring notebook" not in proc.stdout


@pytest.mark.browser
def test_independent_apply(practice):
    proc = launch(practice, "--input", "-", "--apply")
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["status"] == "verified"
    assert "Spring notebook" not in proc.stdout
    explicit = launch(practice, "--input", "-", "--apply", "--include-result")
    assert explicit.returncode == 0, explicit.stderr
    assert (
        json.loads(explicit.stdout)["result_text"] == "Brief ready Spring notebook · Kyoto · No map"
    )


def test_check_pack_and_stdin_errors(practice, tmp_path, capsys):
    assert main(["check", str(practice)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "valid"
    assert main(["pack", str(practice), "--out", str(tmp_path / "demo.zip")]) == 0
    assert (tmp_path / "demo.zip").is_file()
    assert main(["run", str(practice), "--apply"]) == 2
    assert "Missing input" in capsys.readouterr().err
    assert main(["pack", str(practice), "--out", str(practice / "inside.zip")]) == 2
    assert not (practice / "inside.zip").exists()


async def test_mcp_default_read_only(practice, tmp_path):
    pytest.importorskip("mcp")
    server = build_mcp(tmp_path)
    assert {tool.name for tool in await server.list_tools()} == {"list_skills", "preview_skill"}
    result = await server.call_tool("list_skills", {})
    assert "preview-brief" in str(result)
    from mcp.server.fastmcp.exceptions import ToolError

    with pytest.raises(ToolError):
        await server.call_tool("preview_skill", {"name": "../preview-brief"})


@pytest.mark.browser
async def test_mcp_stdio(practice, tmp_path):
    pytest.importorskip("mcp")
    import os

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {
        k: v
        for k, v in os.environ.items()
        if k in {"PLAYWRIGHT_BROWSERS_PATH", "PYTHONUTF8", "LOCALAPPDATA", "SYSTEMROOT"}
    }
    server = StdioServerParameters(
        command=sys.executable,
        args=["-I", "-m", "skyskill", "mcp", str(tmp_path), "--allow-demo"],
        env=env,
    )
    async with stdio_client(server) as streams, ClientSession(*streams) as session:
        await session.initialize()
        result = await session.call_tool(
            "run_demo_skill", {"name": practice.name, "inputs": SAMPLE_INPUT}
        )
        assert not result.isError
        assert result.structuredContent["status"] == "verified"
