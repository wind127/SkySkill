"""The same parameter contract drives Studio, agents and CLI binding."""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Any

from .models import Parameter, Workflow
from .safety import SkySkillError

Value = str | int | float | bool
Bindings = dict[str, Value]


def _schema(item: Parameter) -> dict[str, Any]:
    out: dict[str, Any] = {"title": item.label}
    if item.kind == "boolean":
        out["type"] = "boolean"
    elif item.kind == "number":
        out.update(type="number", minimum=-1e15, maximum=1e15)
    else:
        out.update(type="string", minLength=1, maxLength=8192)
        if item.kind in {"date", "email"}:
            out["format"] = item.kind
        if item.kind == "option":
            out["description"] = "Visible option label"
    return out


def parameter_schema(workflow: Workflow) -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": workflow.name,
        "type": "object",
        "properties": {p.name: _schema(p) for p in workflow.parameters},
        "required": [p.name for p in workflow.parameters],
        "additionalProperties": False,
    }


def _valid(kind: str, value: object) -> bool:
    if kind == "boolean":
        return type(value) is bool
    if kind == "number":
        return (
            type(value) in (float, int)
            and isinstance(value, (float, int))
            and abs(value) <= 1e15
            and math.isfinite(value)
        )
    if not isinstance(value, str) or not 0 < len(value) <= 8192 or "\x00" in value:
        return False
    if kind != "multiline" and any(c in value for c in "\r\n"):
        return False
    if kind == "date":
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if kind == "email":
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value))
    return True


def bind(workflow: Workflow, values: dict[str, Any]) -> Bindings:
    expected = {p.name for p in workflow.parameters}
    if set(values) - expected:
        raise SkySkillError("Unexpected input. Check parameters.schema.json.")
    missing = sorted(expected - values.keys())
    if missing:
        raise SkySkillError("Missing input: " + ", ".join(missing))
    for p in workflow.parameters:
        if not _valid(p.kind, values[p.name]):
            raise SkySkillError(f"Invalid {p.kind} input for {p.name}.")
    return {key: values[key] for key in sorted(expected)}
