"""Independent DOM outcome oracles and paired layout interventions on local fixtures."""

from __future__ import annotations

import asyncio
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from playwright.async_api import Page, Route

from .capture import WebCapture, demonstrate, select_sample
from .evaluation import FIXTURES
from .inputs import Bindings
from .learn import learn, revise
from .models import Source, Step, Workflow
from .runtime import execute, preflight
from .safety import DEMO_URL, SkySkillError
from .vision import analyze
from .web import WebDriver, web_page


@dataclass(frozen=True)
class Task:
    key: str
    inputs: Bindings
    expected: str
    actions: tuple[str, ...]
    approvals: tuple[str, ...]
    intent_pattern: str
    forbidden: tuple[str, ...] = ()
    exclude_intent: str = ""

    @property
    def source(self) -> Source:
        return Source(
            kind="web",
            url=DEMO_URL if self.key == "fieldnotes" else "https://lab.skyskill.test/" + self.key,
        )


DISTANCE = r"distance|miles?|kilomet(?:er|re)s?|英里|公里|距离"
TEMPERATURE = r"temperature|celsius|fahrenheit|温度|摄氏|华氏"

TASKS = (
    Task(
        "fieldnotes",
        {"trip_title": "Spring notebook", "region": "Kyoto", "include_a_map": False},
        "Brief ready Spring notebook · Kyoto · No map",
        ("fill", "select", "toggle", "click", "verify"),
        (),
        "trip|travel|itinerary|旅行|行程",
        ("dolomites", "iceland", "copper weekend"),
    ),
    Task(
        "catalog",
        {"book_title": "Small Things"},
        "Found 1 · Small Things Like These",
        ("fill", "press", "verify"),
        ("s02",),
        "book|library|catalog|search|图书|搜索",
        ("dispossessed",),
    ),
    Task(
        "parcel",
        {"parcels": 5, "weight": 1.5, "service": "Express"},
        "Total 7.5 kg · Express",
        ("fill", "fill", "select", "click", "verify"),
        ("s04",),
        "weight|parcel|shipment|package|包裹|重量",
    ),
    Task(
        "handoff",
        {"project": "青山", "note": "检查图例"},
        "青山 · 检查图例",
        ("fill", "click", "fill", "click", "verify"),
        ("s02", "s04"),
        "project|handoff|card|项目|交接|卡片",
        ("夏日", "更新清单"),
    ),
    Task(
        "schedule",
        {"attendee_email": "second@example.test", "room": "Orchard"},
        "Room Orchard · second@example.test",
        ("fill", "fill", "click", "verify"),
        ("s03",),
        "schedule|attendee|workshop|room|日程|会议",
        ("cedar", "first@example.test"),
    ),
    # Identical control metadata, actions and demonstration values. Different
    # units in the surrounding pixels are the only task-specific semantic clue.
    Task(
        "panel-a",
        {"value": 5},
        "8.05 kilometers",
        ("fill", "click", "verify"),
        ("s02",),
        DISTANCE,
        ("16.09",),
        TEMPERATURE,
    ),
    Task(
        "panel-b",
        {"value": 20},
        "68 degrees Fahrenheit",
        ("fill", "click", "verify"),
        ("s02",),
        TEMPERATURE,
        ("50 degrees",),
        DISTANCE,
    ),
)


async def _fixture(page: Page, task: Task) -> None:
    if task.key == "fieldnotes":
        return
    html = (FIXTURES / "lab.html").read_text(encoding="utf-8")

    async def local_only(route: Route) -> None:
        if route.request.url == task.source.url:
            await route.fulfill(content_type="text/html; charset=utf-8", body=html)
        else:
            await route.abort()

    await page.route("**/*", local_only)


async def _demonstrate(page: Page, key: str) -> None:
    if key == "fieldnotes":
        await demonstrate(page, pace=0.08)
        return
    if key == "catalog":
        await page.get_by_label("Book title").press_sequentially("Dispossessed", delay=10)
        await page.get_by_label("Book title").press("Enter")
    elif key == "parcel":
        await page.get_by_label("Parcels").fill("2")
        await page.get_by_label("Weight").fill("7")
        await select_sample(page.get_by_label("Service"), "Priority")
        await page.get_by_role("button", name="Calculate total").click()
    elif key == "handoff":
        await page.get_by_label("项目名").fill("夏日")
        await page.get_by_role("button", name="下一步").click()
        await page.get_by_label("备注").fill("更新清单")
        await page.get_by_role("button", name="预览卡片").click()
    elif key == "schedule":
        await page.get_by_label("Attendee email").fill("first@example.test")
        await page.get_by_label("Room").fill("Cedar")
        await page.get_by_role("button", name="View schedule").click()
    elif key in {"panel-a", "panel-b"}:
        await page.get_by_label("Value").fill("10")
        await page.get_by_role("button", name="Convert").click()
    await page.get_by_role("status").wait_for()
    await asyncio.sleep(0.10)


async def learn_once(task: Task, directory: Path, need_frames: bool) -> Workflow:
    async with web_page(task.source) as page:
        await _fixture(page, task)
        cap = WebCapture(page, task.source, directory, video=need_frames, toolbar=False)
        await cap.start()
        try:
            await _demonstrate(page, task.key)
            trace = await cap.finish()
        finally:
            await cap.abort()
    return learn(trace, "benchmark-" + task.key)


class Instrumented(WebDriver):
    """Count literal-ID availability on the same live states visited by the real driver."""

    def __init__(self, page: Page, source: Source):
        super().__init__(page, source, 1800)
        self.id_available = 0
        self.id_attempts = 0

    async def perform(self, step: Step, params: Bindings) -> str:
        if step.target.element_id or step.target.test_id:
            self.id_attempts += 1
            target = step.target
            ok = await self.page.evaluate(
                """({id,test}) => {
              const controls=Array.from(document.querySelectorAll('*')).filter(el=>el.getClientRects().length>0);
              return Boolean((id && controls.filter(el=>el.id===id).length===1) ||
                (test && controls.filter(el=>el.getAttribute('data-testid')===test).length===1));
            }""",
                {"id": target.element_id, "test": target.test_id},
            )
            if ok:
                self.id_available += 1
        return await super().perform(step, params)


async def _shift(page: Page, task: Task) -> None:
    if task.key == "fieldnotes":
        return
    await page.evaluate("""() => {
        document.body.classList.add('shifted');
        document.querySelectorAll('label[for]').forEach(label=>{
          const input=document.getElementById(label.htmlFor);
          input.id='new-'+input.id;
          label.htmlFor=input.id;
        });
        document.querySelectorAll('button,output').forEach(el=>el.id='new-'+el.id);
        document.querySelectorAll('[data-testid]').forEach(el=>el.removeAttribute('data-testid'));
    }""")


async def _probe(task: Task, plan: Workflow, variant: str, values: Bindings) -> dict[str, Any]:
    shifted = variant == "shifted"
    valid_ops = tuple(s.op for s in plan.steps) == task.actions
    valid_inputs = set(values) == {p.name for p in plan.parameters}
    valid_gates = sorted(plan.approvals) == list(task.approvals)
    info: dict[str, Any] = {
        "case": task.key,
        "variant": variant,
        "passed": False,
        "steps_match": valid_ops,
        "inputs_match": valid_inputs,
        "gates_match": valid_gates,
    }
    if not (valid_ops and valid_inputs and valid_gates):
        info["observed_actions"] = [s.op for s in plan.steps]
        info["observed_parameters"] = [p.name for p in plan.parameters]
        return info
    params = preflight(plan, values, set(task.approvals))
    async with web_page(task.source, width=916 if shifted else 1280, timeout_ms=2400) as page:
        await _fixture(page, task)
        url = DEMO_URL + "remix" if shifted and task.key == "fieldnotes" else task.source.url
        await page.goto(url or "")
        if shifted:
            await _shift(page, task)
        driver = Instrumented(page, task.source)
        result = await execute(plan, params, driver)
        actual = ""
        if await page.get_by_role("status").count() == 1:
            actual = " ".join((await page.get_by_role("status").inner_text()).split())
        info.update(
            {
                "passed": result.status == "verified" and actual == task.expected,
                "status": result.status,
                "outcome_match": actual == task.expected,
                "literal_id_matches": driver.id_available,
                "literal_id_attempts": driver.id_attempts,
                "strategies": [step.locator for step in result.steps],
            }
        )
        if not result.ok:
            info.update(error=result.error, stopped_at=result.steps[-1].id)
    return info


async def _negative(plan: Workflow) -> dict[str, Any]:
    plan = revise(plan, verify={plan.steps[-1].id: "trip_title"})
    tests = [
        ("missing", "document.getElementById('preview').remove()", "s04"),
        ("reused-id", "document.getElementById('preview').textContent='Delete everything'", "s04"),
        ("sensitive-purpose", "document.getElementById('trip-title').name='access_token'", "s01"),
        ("unexpected-submit", "document.getElementById('preview').type='submit'", "s04"),
        (
            "duplicate",
            "document.body.append(document.getElementById('preview').cloneNode(true))",
            "s04",
        ),
        (
            "wrong-output",
            "document.getElementById('preview').addEventListener('click',()=>document.getElementById('result').textContent='Wrong brief')",
            "s05",
        ),
        (
            "contradictory",
            "document.getElementById('trip-title').dataset.testid='other';document.getElementById('region').dataset.testid='trip-title'",
            "s01",
        ),
    ]
    records = []
    async with web_page(plan.source, timeout_ms=1200) as page:
        for key, script, expected in tests:
            await page.goto(DEMO_URL)
            await page.evaluate("()=>{" + script + "}")
            result = await execute(
                plan, preflight(plan, TASKS[0].inputs, set()), WebDriver(page, plan.source, 500)
            )
            stopped = result.steps[-1].id
            records.append(
                {
                    "case": key,
                    "passed": result.status == "failed" and stopped == expected,
                    "expected_stop": expected,
                    "actual_stop": stopped,
                    "status": result.status,
                }
            )
    return _summary(records)


def _summary(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {"passed": sum(c["passed"] for c in cases), "total": len(cases), "cases": cases}


def _relevant(task: Task, intent: str) -> bool:
    return bool(re.search(task.intent_pattern, intent, re.I)) and not (
        task.exclude_intent and re.search(task.exclude_intent, intent, re.I)
    )


async def _vision(
    task: Task, plan: Workflow, folder: Path, port: int, model: str
) -> dict[str, Any]:
    started = time.perf_counter()
    result: dict[str, Any] = {"case": task.key, "passed": False}
    try:
        annotated = await asyncio.to_thread(
            analyze, folder, plan.name, provider="local", model=model, port=port, frame_limit=2
        )
        values = {
            p.name: task.inputs[old.name]
            for p, old in zip(annotated.parameters, plan.parameters, strict=True)
        }
        report = await _probe(task, annotated, "shifted", values)
        relevant = _relevant(task, annotated.intent)
        descriptions = " ".join(
            [
                annotated.intent,
                *[s.title for s in annotated.steps],
                *[p.name for p in annotated.parameters],
            ]
        )
        reusable = not any(v.casefold() in descriptions.casefold() for v in task.forbidden)
        same_graph = (
            [(s.op, s.target, s.key, s.evidence) for s in plan.steps]
            == [(s.op, s.target, s.key, s.evidence) for s in annotated.steps]
            and plan.approvals == annotated.approvals
            and [p.kind for p in plan.parameters] == [p.kind for p in annotated.parameters]
        )
        precise = all(
            old.title == new.title
            for old, new in zip(plan.steps, annotated.steps, strict=True)
            if old.op == "press" or old.approval_reason(plan.source)
        )
        result.update(
            {
                "passed": relevant and reusable and same_graph and precise and report["passed"],
                "intent": annotated.intent,
                "intent_keyword": relevant,
                "no_fixture_values": reusable,
                "graph_unchanged": same_graph,
                "key_and_gated_titles_preserved": precise,
                "replay": report["passed"],
                "parameters": list(values),
            }
        )
    except SkySkillError as exc:
        result["error"] = str(exc)
    result["elapsed_s"] = round(time.perf_counter() - started, 2)
    return result


async def browser_suite(local_vision: bool, port: int, model: str) -> dict[str, Any]:
    cases = []
    annotations = []
    controls = []
    rule_intents = []
    negative: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="skyskill-eval-") as tmp:
        for task in TASKS:
            folder = Path(tmp) / task.key
            plan = await learn_once(task, folder, local_vision)
            rule_intents.append(
                {
                    "case": task.key,
                    "intent": plan.intent,
                    "intent_keyword": _relevant(task, plan.intent),
                }
            )
            if task.exclude_intent:
                controls.append(
                    (plan.parameters, [(s.op, s.target, s.key, s.param) for s in plan.steps])
                )
            for variant in ("original", "shifted"):
                cases.append(await _probe(task, plan, variant, task.inputs))
            if task.key == "fieldnotes":
                negative = await _negative(plan)
            if local_vision:
                annotations.append(await _vision(task, plan, folder, port, model))
    stats = _summary(cases)
    stats["rules_intents"] = rule_intents
    stats["paired_controls_identical"] = len(controls) == 2 and controls[0] == controls[1]
    stats["literal_ids"] = {
        variant: {
            key: sum(c.get("literal_id_" + key, 0) for c in cases if c["variant"] == variant)
            for key in ("matches", "attempts")
        }
        for variant in ("original", "shifted")
    }
    result = {"browser": stats, "negative_replay": negative}
    if local_vision:
        result["vision"] = {"model": model, "keyframes_per_task": 2, **_summary(annotations)}
    return result
