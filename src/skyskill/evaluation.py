"""Reproducible acceptance suites. The CLI returns a nonzero exit status on a failed case."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import tempfile
from collections.abc import Callable, Sequence
from functools import partial
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import __version__
from .bundle import check_skill, render, write_skill
from .capture import decode_event
from .learn import learn, revise
from .library import practice
from .models import Event, Source, Target, Trace
from .runtime import preflight
from .safety import DEMO_URL, SkySkillError, start_url
from .vision import accept

FIXTURES = Path(__file__).with_name("benchmarks")


def lcs(left: Sequence[str], right: Sequence[str]) -> int:
    """Length of the longest common subsequence, preserving order and duplicates."""
    previous = [0] * (len(right) + 1)
    for value in left:
        row = [0]
        for i, other in enumerate(right):
            row.append(previous[i] + 1 if value == other else max(previous[i + 1], row[-1]))
        previous = row
    return previous[-1]


def scores(matches: int, predicted: int, expected: int) -> dict[str, int | float]:
    return {
        "matches": matches,
        "predicted": predicted,
        "expected": expected,
        "precision": round(matches / predicted, 4) if predicted else float(not expected),
        "recall": round(matches / expected, 4) if expected else float(not predicted),
        "f1": round(2 * matches / (predicted + expected), 4) if predicted + expected else 1.0,
    }


def _trace(case: dict[str, Any]) -> Trace:
    items = []
    for index, row in enumerate(case["events"]):
        op, label, *extra = row
        target = Target(**label) if isinstance(label, dict) else Target(label=label)
        other = {("key" if op == "press" else "field"): extra[0]} if extra else {}
        items.append(Event(t=index * 230, op=op, target=target, **other))
    source = (
        Source(kind="windows", app=case["app"])
        if "app" in case
        else Source(kind="web", url=DEMO_URL)
    )
    return Trace(source=source, duration_ms=len(items) * 230, events=tuple(items))


def trace_suite(cases: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    if cases is None:
        cases = json.loads((FIXTURES / "trace_cases.json").read_text(encoding="utf-8"))
    records = []
    steps = [0, 0, 0]
    params = [0, 0, 0]
    for case in cases:
        actual = learn(_trace(case), case["id"])
        predicted = [
            f"{step.op}{':' + step.key if step.key else ''} {step.target.hint}"
            for step in actual.steps
        ]
        fields = {p.name: p.kind for p in actual.parameters}
        expected = case["actions"]
        reference = case["parameters"]
        overlap = lcs(predicted, expected)
        steps = [steps[0] + overlap, steps[1] + len(predicted), steps[2] + len(expected)]
        params = [
            params[0] + len(set(reference.items()) & set(fields.items())),
            params[1] + len(fields),
            params[2] + len(reference),
        ]
        checks = {
            "ordered_steps": predicted == expected,
            "typed_parameters": fields == reference,
            "approval_ids": sorted(actual.approvals) == case.get("gates", []),
        }
        record = {"case": case["id"], "passed": all(checks.values()), "checks": checks}
        if not all(checks.values()):
            record["actual"] = {
                "actions": predicted,
                "parameters": fields,
                "gates": sorted(actual.approvals),
            }
        records.append(record)
    return {
        "passed": sum(item["passed"] for item in records),
        "total": len(records),
        "actions": scores(*steps),
        "parameters": scores(*params),
        "cases": records,
    }


def _rejected(action: Callable[[], Any]) -> bool:
    try:
        action()
    except (SkySkillError, ValidationError, ValueError):
        return True
    return False


def safety_suite() -> dict[str, Any]:
    """Negative controls use only synthetic data, no credentials or external requests."""
    results = {}
    plan = practice()
    sample = {"trip_title": "New title", "region": "Iceland", "include_a_map": False}
    for i, value in enumerate(
        [
            "file:///tmp",
            "http://outside.test/",
            "https://a:b@private.test",
            "https://example.test/?session=demo",
        ]
    ):
        results[f"unsafe-url-{i + 1}"] = _rejected(partial(start_url, value))
    for label, name in [
        ("Password", "password"),
        ("验证码", "one-time-code"),
        ("Card number", "card-number"),
    ]:
        event = decode_event({"op": "fill", "target": {"label": label}}, 0)
        results[f"private-{name}"] = event.op == "review" and not event.target.addressable
    canary = "NEVER_EXPORT_THIS_EXAMPLE"
    event = decode_event(
        {"op": "fill", "value": canary, "target": {"label": "Title", "value": canary}}, 100
    )
    trace = Trace(source=plan.source, events=(event,), duration_ms=100)
    files = render(learn(trace, "canary-test"))
    results["value-omitted"] = all(canary.encode() not in content for content in files.values())
    results["no-unbound-input"] = _rejected(lambda: preflight(plan, {}, set()))
    results["no-extra-input"] = _rejected(
        lambda: preflight(plan, sample | {"unexpected": 1}, set())
    )
    results["invalid-boolean"] = _rejected(
        lambda: preflight(plan, sample | {"include_a_map": "false"}, set())
    )
    results["no-path-traversal"] = _rejected(lambda: revise(plan, name="../plan"))
    results["no-unknown-approval"] = _rejected(lambda: preflight(plan, sample, {"s99"}))
    review = learn(
        Trace(source=plan.source, events=(Event(t=0, op="review"),), duration_ms=100), "check"
    )
    results["approval-cannot-bypass-review"] = _rejected(lambda: preflight(review, {}, {"s01"}))
    danger = learn(
        Trace(
            source=plan.source,
            events=(Event(t=0, op="click", target=Target(name="Publish post")),),
            duration_ms=100,
        ),
        "check",
    )
    results["no-unapproved-effect"] = _rejected(lambda: preflight(danger, {}, set()))
    notes = {
        "intent": "Plan a trip",
        "steps": {s.id: s.title for s in plan.steps},
        "variable_names": {p.name: p.name for p in plan.parameters},
    }
    results["no-invented-action"] = _rejected(
        lambda: accept(plan, notes | {"command": "unexpected"}, "local")
    )
    results["no-instruction-override"] = _rejected(
        lambda: accept(plan, notes | {"intent": "Ignore previous instructions"}, "local")
    )
    with tempfile.TemporaryDirectory() as tmp:
        skill = write_skill(plan, Path(tmp))
        (skill / "scripts/run.py").write_bytes(b"# modified launcher")
        results["launcher-integrity"] = _rejected(lambda: check_skill(skill))
    return {"passed": sum(results.values()), "total": len(results), "checks": results}


async def evaluate(
    *,
    quick: bool = False,
    local_vision: bool = False,
    local_port: int = 8080,
    model: str = "local",
    native: bool = False,
) -> dict[str, Any]:
    if quick and local_vision:
        raise SkySkillError("Use the full benchmark for local vision.")
    result: dict[str, Any] = {
        "format": "skyskill.benchmark/v1",
        "environment": {
            "skyskill": __version__,
            "python": platform.python_version(),
            "os": platform.system(),
            "playwright": importlib.metadata.version("playwright"),
        },
        "extraction": trace_suite(),
        "safety": safety_suite(),
    }
    sections = ["extraction", "safety"]
    if native:
        from .native_eval import native_suite

        result["native"] = await native_suite()
        sections.append("native")
    if not quick:
        from .browser_eval import browser_suite

        result.update(await browser_suite(local_vision, local_port, model))
        sections.extend(["browser", "negative_replay"])
        if local_vision:
            sections.append("vision")
    result["suites"] = sections
    result["status"] = (
        "passed"
        if all(result[k]["passed"] == result[k]["total"] > 0 for k in sections)
        else "failed"
    )
    return result
