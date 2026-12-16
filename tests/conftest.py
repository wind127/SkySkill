import pytest

from skyskill.learn import learn
from skyskill.models import Event, Source, Target, Trace, Workflow
from skyskill.safety import DEMO_URL


@pytest.fixture
def trace() -> Trace:
    title = Target(role="textbox", label="Trip title", element_id="title")
    return Trace(
        source=Source(kind="web", url=DEMO_URL),
        duration_ms=9400,
        events=(
            Event(t=100, op="scroll"),
            Event(t=220, op="focus", target=title),
            Event(t=240, op="click", target=title, x=120, y=74),
            Event(t=400, op="fill", target=title),
            Event(t=500, op="fill", target=title),
            Event(t=610, op="select", target=Target(label="Region")),
            Event(t=900, op="toggle", target=Target(label="Include a map")),
            Event(t=1510, op="click", target=Target(role="button", name="Create draft")),
            Event(t=1910, op="verify", target=Target(role="status")),
        ),
    )


@pytest.fixture
def workflow(trace: Trace) -> Workflow:
    return learn(trace, "build-trip")
