"""Versioned data contracts shared by recorders, learners and the runtime."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from .safety import DEMO_ORIGIN, credential, impactful, origin, safe_text, start_url


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=False)


Label = Annotated[str, Field(max_length=120), AfterValidator(safe_text)]
Title = Annotated[str, Field(min_length=1, max_length=240), AfterValidator(safe_text)]
Slot = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,47}$")]
StepId = Annotated[str, Field(pattern=r"^s[0-9]{2,4}$")]
Timestamp = Annotated[int, Field(strict=True, ge=0, le=86_400_000)]
FieldType = Literal["text", "multiline", "email", "number", "date", "boolean", "option"]
Key = Literal["Enter", "Escape", "Tab", "ArrowDown", "ArrowUp"]
Operation = Literal["click", "fill", "select", "toggle", "press", "verify", "review"]


def check_slug(name: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or len(name) > 64:
        raise ValueError("use a lowercase skill name with single hyphens, up to 64 characters")
    if re.fullmatch(r"con|prn|aux|nul|com\d|lpt\d", name):
        raise ValueError("reserved filename")
    return name


SkillName = Annotated[str, Field(min_length=1, max_length=64), AfterValidator(check_slug)]


class Source(Contract):
    kind: Literal["web", "windows"]
    url: str | None = None
    app: Label | None = None

    @model_validator(mode="after")
    def validate_source(self) -> Source:
        if self.kind == "web":
            if not self.url or self.app or start_url(self.url) != self.url:
                raise ValueError("a web source requires a canonical, clean URL")
        elif self.url or not self.app or not re.fullmatch(r"[\w .()-]+\.exe", self.app, re.I):
            raise ValueError("a Windows source requires an executable basename")
        return self

    @property
    def is_demo(self) -> bool:
        return bool(self.url and origin(self.url) == DEMO_ORIGIN)


class Target(Contract):
    """Independent semantic locator candidates, never raw selectors or coordinates."""

    role: Label = Field(default="", pattern=r"^(?:[a-zA-Z][a-zA-Z0-9-]*)?$")
    name: Label = ""
    label: Label = ""
    test_id: Label = ""
    element_id: Label = ""
    placeholder: Label = ""
    automation_id: Label = ""
    submit: bool = Field(default=False, strict=True)

    @property
    def hint(self) -> str:
        return (
            self.label
            or self.name
            or self.placeholder
            or self.test_id
            or self.element_id
            or self.automation_id
            or self.role
            or "control"
        )

    @property
    def evidence(self) -> str:
        return " ".join(
            (
                self.name,
                self.label,
                self.placeholder,
                self.test_id,
                self.element_id,
                self.automation_id,
            )
        )

    @property
    def addressable(self) -> bool:
        return bool(self.evidence.strip() or self.role in {"status", "alert"})


class Event(Contract):
    t: Timestamp
    op: Literal["click", "fill", "select", "toggle", "press", "verify", "review", "focus", "scroll"]
    target: Target = Target()
    key: Key | None = None
    field: FieldType | None = None
    x: int | None = Field(default=None, ge=0, le=65535, strict=True)
    y: int | None = Field(default=None, ge=0, le=65535, strict=True)
    reason: Label = ""

    @model_validator(mode="after")
    def validate_event(self) -> Event:
        if (self.op == "press") != (self.key is not None):
            raise ValueError("press events require a supported key")
        if credential(self.target.evidence):
            raise ValueError("sensitive controls must be recorded as anonymous review steps")
        return self


class Frame(Contract):
    t: Timestamp
    file: str = Field(pattern=r"^frames/[0-9]{5}\.jpg$")
    change: float = Field(ge=0.0, le=1.0)


class Trace(Contract):
    format: Literal["skyskill.trace/v1"] = "skyskill.trace/v1"
    source: Source
    duration_ms: Timestamp
    events: tuple[Event, ...] = Field(min_length=1, max_length=5000)
    frames: tuple[Frame, ...] = Field(default=(), max_length=5000)
    video: Literal["screen.webm"] | None = None
    width: int = Field(default=1280, ge=1, le=16384)
    height: int = Field(default=800, ge=1, le=16384)

    @model_validator(mode="after")
    def ordered(self) -> Trace:
        for items in (self.events, self.frames):
            times = [item.t for item in items]
            if times != sorted(times) or (times and times[-1] > self.duration_ms):
                raise ValueError("invalid recording timeline")
        if len({frame.file for frame in self.frames}) != len(self.frames):
            raise ValueError("duplicate frame reference")
        return self


class Parameter(Contract):
    name: Slot
    kind: FieldType
    label: Title


class Step(Contract):
    id: StepId
    op: Operation
    target: Target
    title: Title
    evidence: tuple[Annotated[int, Field(strict=True, ge=0, lt=5000)], ...] = Field(
        min_length=1, max_length=5000
    )
    t: Timestamp
    param: Slot | None = None
    key: Key | None = None
    contains: Slot | None = None

    @model_validator(mode="after")
    def validate_step(self) -> Step:
        if (self.op in {"fill", "select", "toggle"}) != bool(self.param):
            raise ValueError("binding mismatch")
        if (self.op == "press") != (self.key is not None):
            raise ValueError("unsupported key")
        if self.contains and self.op != "verify":
            raise ValueError("only a verification can check result text")
        if self.op != "review" and (
            not self.target.addressable or credential(self.target.evidence)
        ):
            raise ValueError("unusable or private target")
        return self

    def approval_reason(self, source: Source) -> str | None:
        if self.op == "review":
            return "Manual review required. Record this step again or edit the workflow."
        if self.op == "verify":
            return None
        if self.op == "press" and self.key == "Enter":
            return "Enter may submit a form."
        if self.op in {"click", "press", "toggle"}:
            if self.target.submit or impactful(self.target.evidence):
                return "This control may change or share data."
            if not source.is_demo and self.op == "click":
                return "Review the effect of this live control."
        return None


class Workflow(Contract):
    format: Literal["skyskill.workflow/v1"] = "skyskill.workflow/v1"
    name: SkillName
    intent: Title
    source: Source
    parameters: tuple[Parameter, ...] = Field(default=(), max_length=100)
    steps: tuple[Step, ...] = Field(min_length=1, max_length=300)
    analysis: Literal["rules", "local", "openai"] = "rules"

    @model_validator(mode="after")
    def validate_plan(self) -> Workflow:
        params = {item.name: item.kind for item in self.parameters}
        if len(params) != len(self.parameters):
            raise ValueError("duplicate parameters")
        if len({item.id for item in self.steps}) != len(self.steps):
            raise ValueError("duplicate steps")
        used: set[str] = set()
        for step in self.steps:
            if step.param:
                if step.param not in params:
                    raise ValueError("unknown parameter")
                kind = params[step.param]
                op = {"boolean": "toggle", "option": "select"}.get(kind, "fill")
                if op != step.op:
                    raise ValueError("incorrect parameter type")
                used.add(step.param)
            if step.contains and (step.contains not in used or params[step.contains] == "boolean"):
                raise ValueError("verification requires an earlier, non-boolean parameter")
            if self.source.kind == "windows" and step.op in {"select", "press"}:
                raise ValueError("unsupported Windows step")
        if set(params) != used:
            raise ValueError("unused parameter")
        return self

    @property
    def approvals(self) -> dict[str, str]:
        return {s.id: reason for s in self.steps if (reason := s.approval_reason(self.source))}

    @property
    def has_outcome(self) -> bool:
        return self.steps[-1].op == "verify"
