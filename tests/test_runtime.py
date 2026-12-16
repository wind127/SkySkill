import pytest

from skyskill.capture import decode_event
from skyskill.learn import revise
from skyskill.models import Event, Target
from skyskill.runtime import execute, preflight, preview, replay
from skyskill.safety import SkySkillError

DATA = {"trip_title": "Private name", "region": "Iceland", "include_a_map": True}


def test_no_input_leaks(workflow):
    assert "Private name" not in str(preview(workflow))
    assert preview(workflow)["approvals"].keys() == {"s04"}
    for supplied in (set(), {"s04", "s09"}):
        with pytest.raises(SkySkillError):
            preflight(workflow, DATA, supplied)
    assert preflight(workflow, DATA, {"s04"}) == DATA


async def test_preflight_before_launch(workflow, monkeypatch):
    monkeypatch.setattr(
        "skyskill.web.web_page", lambda *args, **kwargs: pytest.fail("opened browser")
    )
    with pytest.raises(SkySkillError, match="Approval"):
        await replay(workflow, DATA, set())


async def test_no_retry_or_value_leak_on_failure(workflow):
    calls = []

    class Broken:
        async def perform(self, step, params):
            calls.append(step.id)
            if step.id == "s04":
                raise RuntimeError(f"Unable to submit {params['trip_title']}")
            return "label"

    report = await execute(workflow, DATA, Broken())
    assert report.status == "failed"
    assert calls == ["s01", "s02", "s03", "s04"]
    assert "Private name" not in report.model_dump_json()
    assert report.steps[-1].state == "failed"


async def test_no_proof_no_verified_status(workflow):
    class Driver:
        async def perform(self, step, params):
            return "test"

    report = await execute(revise(workflow, drop={"s05"}), DATA, Driver())
    assert report.status == "completed"


def test_page_never_supplies_input_values():
    decoded = decode_event(
        {"op": "fill", "value": "not-captured", "target": {"label": "Project", "admin": True}}, 123
    )
    assert decoded == Event(t=123, op="fill", target=Target(label="Project"))
    assert "not-captured" not in decoded.model_dump_json()
    for raw in [
        {"op": "shell"},
        {"op": "press", "key": "p"},
        {"op": "fill", "target": {"name": "Password"}},
        {"op": "click", "target": {"name": "a@b.test"}},
        {"op": "click", "target": {"label": "密码"}},
    ]:
        assert decode_event(raw, 12).op == "review"
