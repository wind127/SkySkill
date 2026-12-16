import json

import pytest

from skyskill.evaluation import FIXTURES, evaluate, lcs, scores, trace_suite
from skyskill.safety import SkySkillError


def test_ground_truth_detects_a_mutated_answer():
    first = json.loads((FIXTURES / "trace_cases.json").read_text(encoding="utf-8"))[0]
    first["actions"] = ["click Other", "fill Query"]
    first["parameters"] = {"other": "text"}
    first["gates"] = []
    report = trace_suite([first])
    assert report["passed"] == 0
    assert report["actions"]["matches"] == 1
    assert report["parameters"]["f1"] == 0
    assert not report["cases"][0]["checks"]["approval_ids"]


def test_sequence_scoring_is_ordered():
    assert lcs(["a", "b", "c"], ["b", "c", "a"]) == 2
    assert lcs(["a", "a"], ["a", "a", "b"]) == 2
    assert scores(2, 3, 2)["f1"] == 0.8


async def test_quick_benchmark():
    report = await evaluate(quick=True)
    assert report["status"] == "passed"
    assert report["suites"] == ["extraction", "safety"]
    assert report["extraction"]["total"] >= 18
    assert report["safety"]["total"] >= 18
    with pytest.raises(SkySkillError):
        await evaluate(quick=True, local_vision=True)


@pytest.mark.browser
async def test_generalization_and_negative_outcomes():
    report = await evaluate()
    assert report["status"] == "passed"
    assert report["browser"]["total"] >= 14
    assert report["browser"]["paired_controls_identical"]
    ambiguous = [
        item for item in report["browser"]["rules_intents"] if item["case"].startswith("panel-")
    ]
    assert len(ambiguous) == 2
    assert ambiguous[0]["intent"] == ambiguous[1]["intent"]
    assert not any(item["intent_keyword"] for item in ambiguous)
    assert all(case["outcome_match"] for case in report["browser"]["cases"])
    assert report["browser"]["literal_ids"]["shifted"]["matches"] == 0
    assert all(case["status"] == "failed" for case in report["negative_replay"]["cases"])
    assert report["negative_replay"]["total"] >= 7
    assert "vision" not in report
