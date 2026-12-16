"""Preview, preflight and fail-stop execution. The runtime never executes model code."""

from __future__ import annotations

from typing import Any, Literal, Protocol

from .inputs import Bindings, bind, parameter_schema
from .models import Contract, Step, Workflow
from .safety import SkySkillError


class StepResult(Contract):
    id: str
    op: str
    state: Literal["done", "failed"]
    locator: str | None = None


class Report(Contract):
    status: Literal["verified", "completed", "failed"]
    steps: tuple[StepResult, ...]
    error: str | None = None
    result_text: str | None = None

    @property
    def ok(self) -> bool:
        return self.status in {"verified", "completed"}


class Driver(Protocol):
    async def perform(self, step: Step, params: Bindings) -> str: ...


def preview(workflow: Workflow) -> dict[str, Any]:
    """Intentionally free of input values, recorded media and driver imports."""
    return {
        "status": "preview",
        "name": workflow.name,
        "intent": workflow.intent,
        "source": workflow.source.model_dump(exclude_none=True),
        "input_schema": parameter_schema(workflow),
        "steps": [
            s.model_dump(exclude={"evidence", "t"}, exclude_none=True) for s in workflow.steps
        ],
        "approvals": workflow.approvals,
        "blocked": any(s.op == "review" for s in workflow.steps),
        "outcome_check": workflow.has_outcome,
    }


def preflight(workflow: Workflow, values: dict[str, Any], approvals: set[str]) -> Bindings:
    if any(s.op == "review" for s in workflow.steps):
        raise SkySkillError("Unresolved manual step. Review the demonstration before replay.")
    bound = bind(workflow, values)
    required = set(workflow.approvals)
    if approvals - required:
        raise SkySkillError("Unexpected approval. Preview the current workflow first.")
    if required - approvals:
        raise SkySkillError(
            "Approval required for " + ", ".join(sorted(required - approvals)) + "."
        )
    return bound


async def execute(workflow: Workflow, params: Bindings, driver: Driver) -> Report:
    results: list[StepResult] = []
    for step in workflow.steps:
        try:
            selected = await driver.perform(step, params)
        except Exception as exc:
            # Automation exceptions can contain actual values, HTML, URLs or local paths.
            message = (
                str(exc)
                if isinstance(exc, SkySkillError)
                else "Control failed. Check the target and current state."
            )
            results.append(StepResult(id=step.id, op=step.op, state="failed"))
            return Report(status="failed", steps=tuple(results), error=message)
        results.append(StepResult(id=step.id, op=step.op, state="done", locator=selected))
    return Report(
        status="verified" if workflow.has_outcome else "completed",
        steps=tuple(results),
        result_text=getattr(driver, "result_text", None) if workflow.has_outcome else None,
    )


async def replay(
    workflow: Workflow,
    values: dict[str, Any],
    approvals: set[str],
    *,
    headed: bool = False,
    window: str | None = None,
    timeout_ms: int = 5000,
    include_result: bool = False,
) -> Report:
    """Call only on explicit apply. Complete all checks before opening a browser or window."""
    params = preflight(workflow, values, approvals)
    if include_result and not workflow.has_outcome:
        raise SkySkillError("A final verification step is required for result text.")
    if not 250 <= timeout_ms <= 60_000:
        raise SkySkillError("Timeout must be between 250 and 60000 milliseconds.")
    if workflow.source.kind == "windows":
        if not window:
            raise SkySkillError("Supply the exact title of the open Windows window.")
        from .native import native_replay

        return await native_replay(
            workflow, params, window, timeout_ms, include_result=include_result
        )
    from .web import WebDriver, web_page

    async with web_page(workflow.source, headed=headed, timeout_ms=timeout_ms) as page:
        await page.goto(workflow.source.url or "", wait_until="domcontentloaded")
        return await execute(
            workflow,
            params,
            WebDriver(
                page,
                workflow.source,
                timeout_ms,
                result_step=workflow.steps[-1].id if include_result else None,
            ),
        )
