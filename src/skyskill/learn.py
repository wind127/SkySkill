"""Learn an editable sequence grounded in the recorded actions."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import cast

from .models import Event, FieldType, Operation, Parameter, Step, Trace, Workflow
from .safety import SkySkillError, compact

_FORMATS: dict[str, FieldType] = {"select": "option", "toggle": "boolean"}
_INPUTS = {"fill", "select", "toggle"}


def snake(label: str, fallback: str = "field") -> str:
    ascii_label = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode()
    spaced = re.sub(r"([a-z])([A-Z])", r"\1_\2", ascii_label)
    words = re.sub("[^a-z0-9]+", "_", spaced.lower()).strip("_")
    if not words:
        return fallback
    if not words[0].isalpha():
        words = f"{fallback}_{words}"
    return words[:42].rstrip("_")


def _parameter(event: Event, used: set[str]) -> Parameter:
    target = event.target
    hints = [
        target.label,
        target.name,
        target.placeholder,
        target.element_id,
        target.test_id,
        target.automation_id,
    ]
    base = next((snake(h, "") for h in hints if snake(h, "").strip("_")), "field")
    if not base[0].isalpha():
        base = f"field_{base.strip('_')}"[:42]
    name = base
    number = 1
    while name in used:
        number += 1
        name = f"{base}_{number}"
    kind = _FORMATS.get(event.op, event.field or "text")
    return Parameter(name=name, label=target.hint, kind=kind)


def _group(trace: Trace) -> list[tuple[Event, list[int]]]:
    """Compress typing bursts but preserve repeated deliberate clicks and nonadjacent edits."""
    groups: list[tuple[Event, list[int]]] = []
    for index, event in enumerate(trace.events):
        if event.op in {"scroll", "focus"}:
            continue
        if groups and event.op in _INPUTS:
            previous, evidence = groups[-1]
            redundant = previous.op == "click" and not previous.target.submit
            if previous.target == event.target and (previous.op == event.op or redundant):
                groups[-1] = (event, [*evidence, index])
                continue
        groups.append((event, [index]))
    return groups


def _title(event: Event, op: Operation) -> str:
    hint = event.target.hint
    return {
        "click": f"Click {hint}",
        "fill": f"Fill {hint}",
        "select": f"Choose {hint}",
        "toggle": f"Set {hint}",
        "press": f"Press {event.key} on {hint}",
        "verify": f"Check that {hint} is visible",
        "review": event.reason or "Review this unsupported or private interaction",
    }[op]


def infer_intent(steps: list[Step], parameters: list[Parameter]) -> str:
    last_click = next((step for step in reversed(steps) if step.op == "click"), None)
    if last_click:
        goal = last_click.target.hint
        if len(goal.split()) == 1 and goal.lower() in {"go", "ok", "submit", "next", "save"}:
            goal = f"Complete the {goal} form"
    elif any(step.op == "press" and step.key == "Enter" for step in steps):
        goal = (
            "Submit the search"
            if any("search" in p.label.lower() for p in parameters)
            else "Submit the form"
        )
    elif parameters:
        goal = "Set the fields"
    else:
        goal = steps[-1].title
    fields = ", ".join(p.label for p in parameters[:4])
    if fields:
        goal = f"{goal} using {fields}"
    return compact(goal[:230]).rstrip(",") or "Review the recorded workflow"


def learn(trace: Trace, name: str, intent: str | None = None) -> Workflow:
    """Convert a private trace into the minimal data required for a new execution."""
    groups = _group(trace)
    if not groups:
        raise SkySkillError("No actionable steps. Demonstrate a click or a field change first.")
    if len(groups) > 300:
        raise SkySkillError("More than 300 steps. Record a shorter task.")
    parameters: list[Parameter] = []
    steps: list[Step] = []
    used: set[str] = set()
    for number, (event, indices) in enumerate(groups, 1):
        op = cast(Operation, event.op)
        if not event.target.addressable or (
            trace.source.kind == "windows" and op in {"select", "press"}
        ):
            op = "review"
        param = None
        if op in _INPUTS:
            param = _parameter(event, used)
            parameters.append(param)
            used.add(param.name)
        steps.append(
            Step(
                id=f"s{number:02d}",
                op=op,
                target=event.target,
                title=_title(event, op),
                t=event.t,
                evidence=tuple(indices),
                param=param.name if param else None,
                key=event.key if op == "press" else None,
            )
        )
    return Workflow(
        name=name,
        intent=compact(intent) if intent else infer_intent(steps, parameters),
        source=trace.source,
        parameters=tuple(parameters),
        steps=tuple(steps),
    )


def revise(
    workflow: Workflow,
    *,
    intent: str | None = None,
    name: str | None = None,
    rename: dict[str, str] | None = None,
    titles: dict[str, str] | None = None,
    drop: set[str] | None = None,
    verify: Mapping[str, str | None] | None = None,
) -> Workflow:
    """Make explicit edits, atomically rebinding all references and revalidating."""
    rename = rename or {}
    titles = titles or {}
    drop = drop or set()
    verify = verify or {}
    step_ids = {step.id for step in workflow.steps}
    if (set(titles) | drop | set(verify)) - step_ids:
        raise SkySkillError("Unknown step ID.")
    if set(rename) - {param.name for param in workflow.parameters}:
        raise SkySkillError("Unknown parameter name.")
    data = workflow.model_dump(mode="json")
    data["name"] = name if name is not None else workflow.name
    data["intent"] = intent if intent is not None else workflow.intent
    data["steps"] = [step for step in data["steps"] if step["id"] not in drop]
    used = {step.get("param") for step in data["steps"]}
    data["parameters"] = [p for p in data["parameters"] if p["name"] in used]
    for p in data["parameters"]:
        p["name"] = rename.get(p["name"], p["name"])
    for step in data["steps"]:
        key = step["id"]
        step["title"] = titles.get(key, step["title"])
        if key in verify:
            step["contains"] = verify[key]
        for prop in ("param", "contains"):
            if step.get(prop):
                step[prop] = rename.get(step[prop], step[prop])
    return Workflow.model_validate(data)
