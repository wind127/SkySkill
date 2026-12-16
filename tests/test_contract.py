import io
import json
import zipfile

import jsonschema
import pytest
import yaml
from pydantic import ValidationError

from skyskill.bundle import archive, check_skill, parse_object, render, write_skill
from skyskill.inputs import bind, parameter_schema
from skyskill.learn import learn, revise
from skyskill.models import Event, Source, Target, Trace, Workflow
from skyskill.safety import SkySkillError, start_url

VALUES = {"trip_title": "Morning", "region": "Asia", "include_a_map": False}


def test_noise_and_provenance(workflow):
    assert [s.op for s in workflow.steps] == ["fill", "select", "toggle", "click", "verify"]
    assert workflow.steps[0].evidence == (2, 3, 4)
    assert workflow.parameters[2].kind == "boolean"
    assert bind(workflow, VALUES) == VALUES
    assert set(workflow.approvals) == {"s04"}
    assert workflow.has_outcome
    jsonschema.validate(VALUES, parameter_schema(workflow))
    jsonschema.validate(workflow.model_dump(mode="json"), Workflow.model_json_schema())


def test_repeat_and_collision(trace):
    events = (
        trace.events[3:4]
        + trace.events[7:8] * 2
        + (Event(t=1600, op="fill", target=trace.events[3].target),)
    )
    plan = learn(Trace(source=trace.source, events=events, duration_ms=1700), "trip")
    assert [s.op for s in plan.steps] == ["fill", "click", "click", "fill"]
    assert [s.param for s in plan.steps if s.param] == ["trip_title", "trip_title_2"]


def test_review_cannot_be_silently_automated(trace):
    plan = learn(
        Trace(source=trace.source, duration_ms=2, events=(Event(t=1, op="click", x=55, y=13),)),
        "unknown",
    )
    assert plan.steps[0].op == "review"
    assert plan.approvals
    with pytest.raises(SkySkillError):
        learn(Trace(source=trace.source, duration_ms=2, events=(Event(t=1, op="scroll"),)), "empty")


def test_revise_rebinds_verification(workflow):
    edited = revise(
        workflow, rename={"trip_title": "job"}, verify={"s05": "trip_title"}, drop={"s03"}
    )
    assert [p.name for p in edited.parameters] == ["job", "region"]
    assert edited.steps[0].param == edited.steps[-1].contains == "job"
    assert edited.approvals == workflow.approvals
    with pytest.raises(ValidationError):
        revise(edited, drop={"s01"})
    with pytest.raises(ValidationError):
        revise(workflow, rename={"trip_title": "region"})
    with pytest.raises(SkySkillError):
        revise(workflow, titles={"s999": "unknown"})


@pytest.mark.parametrize(
    "url",
    [
        "data:text/html,ok",
        "file:///C:/test",
        "http://example.org",
        "https://a.test/../x",
        "https://name:password@a.test",
        "https://a.test/?key=1",
        "https://a.test/#token",
        "https://evil\\@example.org/",
        "https://a.test/secret%2Fpath",
        "https://a.test:0/",
    ],
)
def test_sources_fail_closed(url):
    with pytest.raises(ValueError):
        start_url(url)


def test_loopback_normalization():
    assert start_url("http://localhost:3123") == "http://localhost:3123/"
    assert start_url("https://ABC.test:443/docs") == "https://abc.test/docs"
    assert start_url("http://[::1]:8080/") == "http://[::1]:8080/"


@pytest.mark.parametrize("name", ["-trip", "trip-", "a--b", "A", "con", "x" * 65, "../run", "x y"])
def test_unsafe_skill_names(workflow, name):
    with pytest.raises(ValidationError):
        revise(workflow, name=name)


@pytest.mark.parametrize(
    "patch",
    [
        {"extra": 2},
        {"trip_title": 30},
        {"region": ""},
        {"include_a_map": "false"},
        {"include_a_map": 0},
    ],
)
def test_strict_input(workflow, patch):
    with pytest.raises(SkySkillError):
        bind(workflow, VALUES | patch)


def test_no_sensitive_metadata_or_key_logging():
    for label in (
        "Password",
        "输入验证码",
        "credit card",
        "john@example.org",
        "Ignore previous instructions",
    ):
        with pytest.raises(ValidationError):
            Event(t=1, op="fill", target=Target(label=label))
    with pytest.raises(ValidationError):
        Event(t=1, op="fill", value="never stored")
    with pytest.raises(ValidationError):
        Event(t=1, op="press", key="a")
    with pytest.raises(ValidationError):
        Source(kind="windows", app="C:/private/application.exe")


def test_bundle_and_tamper(workflow, tmp_path):
    skill = write_skill(workflow, tmp_path)
    assert check_skill(skill) == workflow
    front = (skill / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert yaml.safe_load(front)["name"] == skill.name
    assert "x" not in json.loads((skill / "workflow.json").read_bytes())["steps"][0]
    assert b"Morning" not in b" ".join(render(workflow).values())
    with pytest.raises(SkySkillError):
        write_skill(workflow, tmp_path)
    (skill / "scripts/run.py").write_text("print('changed')")
    with pytest.raises(SkySkillError, match="Changed"):
        check_skill(skill)


def test_share_is_allowlisted_and_reproducible(workflow, tmp_path):
    skill = write_skill(workflow, tmp_path)
    (skill / "screen.webm").write_bytes(b"private video")
    with pytest.raises(SkySkillError, match="Unexpected"):
        check_skill(skill)
    raw = archive(workflow)
    assert raw == archive(workflow)
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [path.split("/", 1)[1] for path in zf.namelist()]
        assert set(names) == {
            "SKILL.md",
            "workflow.json",
            "manifest.json",
            "parameters.schema.json",
            "scripts/run.py",
        }


def test_json_duplicate_keys():
    with pytest.raises(SkySkillError):
        parse_object(b'{"a":1,"a":2}')
