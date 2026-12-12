import json
import subprocess

import pytest

from app.eval.benchmark import CASES, ROOT, adr_text_version, run_benchmark, score

LABELS = json.loads((CASES / "cases.json").read_text())


@pytest.mark.parametrize("case", LABELS, ids=[case["id"] for case in LABELS])
def test_case_diff_applies_to_demo_repo(case):
    diff = CASES / f"{case['id']}.diff"
    result = subprocess.run(["git", "apply", "--check", "--directory=demo-repo", str(diff)], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert case["adr_text_version"] == adr_text_version()
    assert case["expected_verdict"] == ("BLOCKED" if case["expected_findings"] else "PASS")


def label(rule_id, line, **extra):
    return {"rule_id": rule_id, "file": "a.py", "line": line, "severity": "BLOCK", **extra}


def test_score_on_hand_made_set():
    results = [
        # One hit and one false positive on another line.
        {"id": "one", "category": "violation", "expected_verdict": "BLOCKED", "verdict": "BLOCKED", "latency_ms": 1.0,
         "expected_findings": [label("R1", 3)], "findings": [label("R1", 3), label("R1", 4)]},
        # A missed violation and a missed known gap.
        {"id": "two", "category": "violation", "expected_verdict": "BLOCKED", "verdict": "PASS", "latency_ms": 2.0,
         "expected_findings": [label("R2", 5)], "findings": []},
        {"id": "three", "category": "known_gap", "expected_verdict": "BLOCKED", "verdict": "PASS", "latency_ms": 3.0,
         "expected_findings": [label("R3", 1, known_gap=True)], "findings": []},
        # The same finding in another case does not match this case's label.
        {"id": "four", "category": "clean", "expected_verdict": "PASS", "verdict": "PASS", "latency_ms": 10.0,
         "expected_findings": [], "findings": []},
    ]
    metrics = score(results)
    assert (metrics["true_positives"], metrics["false_positives"], metrics["false_negatives"]) == (1, 1, 2)
    assert metrics["all"] == {"precision": 0.5, "recall": pytest.approx(1 / 3), "f1": pytest.approx(0.4)}
    assert metrics["without_known_gaps"] == {"precision": 0.5, "recall": 0.5, "f1": 0.5}
    assert metrics["verdict_accuracy"] == 0.5
    assert metrics["verdict_accuracy_without_known_gaps"] == pytest.approx(2 / 3)
    assert (metrics["latency_p50_ms"], metrics["latency_p95_ms"]) == (2.0, 10.0)


def test_full_benchmark_runs():
    benchmark = run_benchmark()
    outcomes = {result["id"]: result["outcome"] for result in benchmark["results"]}
    assert len(outcomes) == len(LABELS)
    assert [case for case, outcome in outcomes.items() if outcome == "FAIL"] == []
    assert {case["id"] for case in LABELS if case["category"] == "known_gap"} == {
        case for case, outcome in outcomes.items() if outcome == "known gap"
    }
    assert benchmark["metrics"]["without_known_gaps"]["f1"] == 1.0
