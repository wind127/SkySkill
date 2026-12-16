"""Opt-in real VLM test. Only the bundled synthetic Fieldnotes page is shown."""

from __future__ import annotations

import asyncio
import io
import os
import secrets
import zipfile

import httpx
import pytest

from skyskill.bundle import check_skill
from skyskill.capture import WebCapture, demonstrate
from skyskill.cli import SAMPLE_INPUT
from skyskill.studio import LocalModel, create_app
from skyskill.web import web_page

pytestmark = [pytest.mark.browser, pytest.mark.live_model]


@pytest.mark.skipif(
    not os.environ.get("SKYSKILL_TEST_MODEL"), reason="Requires explicit local VLM opt-in"
)
async def test_record_auto_analyze_export_and_apply(tmp_path, monkeypatch):
    """Only substitute the user gestures and headless display. Use the real local model."""
    assert os.environ.get("SKYSKILL_TEST_MODEL")
    model = LocalModel(
        model=os.environ["SKYSKILL_TEST_MODEL"],
        port=int(os.environ.get("SKYSKILL_TEST_PORT", "8080")),
    )
    host = "127.0.0.1:18213"
    token = secrets.token_urlsafe(32)
    app = create_app(tmp_path / "library", token, host, local=model)
    start = WebCapture.start

    async def show_once(self):
        assert self.source.is_demo
        await start(self)
        await demonstrate(self.page, pace=0.16)
        self.stop.set()

    monkeypatch.setattr("skyskill.studio.web_page", lambda source, headed=False: web_page(source))
    monkeypatch.setattr(WebCapture, "start", show_once)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://" + host,
        headers={"X-SkySkill-Token": token},
    ) as client:
        response = await client.post(
            "/api/record", json={"name": "learn-brief", "auto_analyze": True}
        )
        response.raise_for_status()
        key = response.json()["id"]
        visited = set()
        for _ in range(1440):
            status = (await client.get("/api/record")).json()
            visited.add(status["state"])
            if status["state"] in ("ready", "error"):
                break
            await asyncio.sleep(0.5)
        assert status["state"] == "ready" and not status["warning"], status
        assert "analyzing" in visited
        path = "/api/skills/" + key
        detail = (await client.get(path)).json()
        assert detail["media"]["video"] and len(detail["media"]["frames"]) >= 2
        revision = detail["revision"]
        zipped = await client.get(path + "/export", params={"revision": revision})
        zipped.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(zipped.content)) as bundle:
            assert len(bundle.namelist()) == 5
            assert all(n.startswith("learn-brief/") and ".." not in n for n in bundle.namelist())
            bundle.extractall(tmp_path / "export")
        plan = check_skill(tmp_path / "export" / "learn-brief")
        assert plan.analysis == "local" and plan.has_outcome
        assert "copper weekend" not in plan.model_dump_json().casefold()
        assert [p.kind for p in plan.parameters] == ["text", "option", "boolean"]
        inputs = {
            p.name: value for p, value in zip(plan.parameters, SAMPLE_INPUT.values(), strict=True)
        }
        result = (
            await client.post(
                path + "/run", json={"revision": revision, "apply": True, "inputs": inputs}
            )
        ).json()
        assert result["status"] == "verified"
        assert " ".join(result["output"].split()) == "Brief ready Spring notebook · Kyoto · No map"
