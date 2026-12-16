"""Local Studio revisions. Only generated drafts go into the export bundle."""

from __future__ import annotations

import hashlib
import re
from contextlib import suppress
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import Field, ValidationError

from .bundle import json_bytes, load_trace, load_workflow, markdown
from .learn import learn, revise, snake
from .models import Contract, SkillName, Slot, StepId, Title, Workflow
from .safety import SkySkillError
from .vision import select_frames

PRACTICE = Path(__file__).parent / "assets" / "practice"
PRACTICE_INTENT = "Preview a Fieldnotes trip brief with a title, region and optional map"


def practice() -> Workflow:
    draft = learn(load_trace(PRACTICE), "plan-field-trip", PRACTICE_INTENT)
    return revise(draft, verify={draft.steps[-1].id: "trip_title"})


class Changes(Contract):
    revision: str = Field(pattern="^[a-f0-9]{16}$")
    name: SkillName | None = None
    intent: Title | None = None
    rename: dict[Slot, Slot] | None = None
    titles: dict[StepId, Title] | None = None
    drop: set[StepId] | None = None
    verify: dict[StepId, Slot | None] | None = None


def fingerprint(workflow: Workflow) -> str:
    return hashlib.sha256(workflow.model_dump_json().encode()).hexdigest()[:16]


class Library:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)

    def project(self, key: str) -> Path:
        if not re.fullmatch(r"practice|[0-9a-f]{32}", key):
            raise SkySkillError("Unknown project.")
        folder = self.root / key
        if folder.is_symlink() or folder.resolve() != folder:
            raise SkySkillError("Linked projects are not supported.")
        return folder

    def recording(self, key: str) -> Path:
        folder = PRACTICE if key == "practice" else self.project(key) / "recording"
        if folder.is_symlink() or folder.resolve() != folder:
            raise SkySkillError("Invalid recording folder.")
        return folder

    def load(self, key: str, revision: str | None = None) -> Workflow:
        file = self.project(key) / "draft.json"
        plan = practice() if key == "practice" and not file.exists() else load_workflow(file)
        if revision is not None and fingerprint(plan) != revision:
            raise SkySkillError("The draft changed. Refresh before trying again.")
        return plan

    def items(self) -> list[dict[str, Any]]:
        projects = []
        for file in self.root.iterdir():
            if re.fullmatch(r"[0-9a-f]{32}", file.name) and not file.is_symlink() and file.is_dir():
                projects.append((file.stat().st_mtime_ns, file.name))
        keys = [item[1] for item in sorted(projects, reverse=True)] + ["practice"]
        entries = []
        for key in keys:
            try:
                plan = self.load(key)
            except (SkySkillError, ValidationError, OSError):
                continue
            entries.append(
                {
                    "id": key,
                    "name": plan.name,
                    "intent": plan.intent,
                    "kind": plan.source.kind,
                    "steps": len(plan.steps),
                }
            )
        return entries

    def save(self, key: str, plan: Workflow, previous: Workflow | None = None) -> None:
        root = self.project(key)
        root.mkdir(exist_ok=True, mode=0o700)
        for part, value in (("previous", previous), ("draft", plan)):
            if value:
                temp = root / f"{uuid4().hex}.tmp"
                with temp.open("xb") as output:
                    output.write(json_bytes(value.model_dump(mode="json", exclude_none=True)))
                temp.replace(root / f"{part}.json")

    def compile(self, key: str, name: str | None) -> Workflow:
        trace = load_trace(self.recording(key))
        plan = learn(trace, name or f"task-{key[:8]}")
        if not name:
            last = next((step for step in reversed(plan.steps) if step.op == "click"), None)
            if last:
                proposed = snake(last.target.hint, "").replace("_", "-").strip("-")
                if proposed:
                    with suppress(ValidationError):
                        plan = revise(plan, name=proposed)
        self.save(key, plan)
        return plan

    def detail(self, key: str) -> dict[str, Any]:
        plan = self.load(key)
        trace = load_trace(self.recording(key))
        return {
            "id": key,
            "revision": fingerprint(plan),
            "workflow": plan.model_dump(mode="json", exclude_none=True),
            "approvals": plan.approvals,
            "media": {
                "duration": trace.duration_ms,
                "video": bool(trace.video),
                "width": trace.width,
                "height": trace.height,
                "frames": [frame.t for frame in trace.frames],
                "selection": [trace.frames.index(frame) for frame in select_frames(trace, 3)]
                if trace.frames
                else [],
                "events": len(trace.events),
            },
            "markdown": markdown(plan),
            "undo": (self.project(key) / "previous.json").is_file(),
        }

    def edit(self, key: str, changes: Changes) -> None:
        current = self.load(key, changes.revision)
        updated = revise(current, **changes.model_dump(exclude={"revision"}, exclude_none=True))
        if current != updated:
            self.save(key, updated, current)

    def undo(self, key: str, revision: str) -> None:
        current = self.load(key, revision)
        self.save(key, load_workflow(self.project(key) / "previous.json"), current)
