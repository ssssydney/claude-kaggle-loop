"""Smoke tests for the attempts.jsonl schema and metric parsing."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# import the runtime
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "runtime"))
from loop import METRIC_RE, META_RE, IterMetric, decide_keep_or_revert, LoopState  # type: ignore  # noqa: E402


def test_metric_regex():
    cases = {
        "METRIC cv=0.8521": ("cv", 0.8521),
        "METRIC cv_holdout=0.8489": ("cv_holdout", 0.8489),
        "METRIC guard_pass=1.0": ("guard_pass", 1.0),
        "METRIC nan_metric=0.0": ("nan_metric", 0.0),
        "METRIC scientific=1.5e-3": ("scientific", 0.0015),
        "  METRIC cv=0.5  ": ("cv", 0.5),  # whitespace
    }
    for line, (name, val) in cases.items():
        m = METRIC_RE.match(line.strip())
        assert m, f"failed to match: {line!r}"
        assert m.group(1) == name
        assert abs(float(m.group(2)) - val) < 1e-9


def test_metric_regex_negatives():
    bad = [
        "metric cv=0.5",      # lowercase 'metric'
        "METRIC=0.5",          # missing name
        "METRIC cv 0.5",       # missing '='
        "# METRIC cv=0.5",     # commented
        "log: METRIC cv=0.5",  # has prefix
    ]
    for line in bad:
        assert not METRIC_RE.match(line.strip()), f"shouldn't match: {line!r}"


def test_meta_regex():
    text = """
def main():
    pass

# AUTORESEARCH-META
# approach: target_encoding_in_cv
# summary: Target encoded 3 high-card cats inside fold loop. Expect +0.005 CV.
"""
    m = META_RE.search(text)
    assert m
    assert m.group("approach") == "target_encoding_in_cv"
    assert m.group("summary").startswith("Target encoded")


def test_decide_keep_or_revert_first_iter():
    state = LoopState(iter=0, best_metric=float("-inf"))
    metric = IterMetric(primary=0.85, holdout=0.84, guard=1.0)
    cfg = {
        "metric_higher_is_better": True,
        "metric_revert_jump": 0.05,
        "primary_metric": "cv",
        "guard_metric": "guard_pass",
        "holdout_metric": "cv_holdout",
    }
    decision, _ = decide_keep_or_revert(metric, state, cfg)
    assert decision == "keep"


def test_decide_keep_or_revert_guard_fail():
    state = LoopState(iter=5, best_metric=0.85)
    metric = IterMetric(primary=0.86, holdout=0.85, guard=0.0)
    cfg = {
        "metric_higher_is_better": True,
        "metric_revert_jump": 0.05,
        "primary_metric": "cv",
        "guard_metric": "guard_pass",
        "holdout_metric": "cv_holdout",
    }
    decision, reason = decide_keep_or_revert(metric, state, cfg)
    assert decision == "revert"
    assert "guard" in reason.lower()


def test_decide_keep_or_revert_nan():
    state = LoopState(iter=5, best_metric=0.85)
    metric = IterMetric(primary=float("nan"), guard=1.0)
    cfg = {
        "metric_higher_is_better": True,
        "metric_revert_jump": 0.05,
        "primary_metric": "cv",
        "guard_metric": "guard_pass",
        "holdout_metric": "cv_holdout",
    }
    decision, _ = decide_keep_or_revert(metric, state, cfg)
    assert decision == "revert"


def test_decide_keep_or_revert_unrealistic_jump():
    state = LoopState(iter=5, best_metric=0.85)
    metric = IterMetric(primary=0.95, holdout=0.84, guard=1.0)  # 0.10 jump (>0.05) is suspicious
    cfg = {
        "metric_higher_is_better": True,
        "metric_revert_jump": 0.05,
        "primary_metric": "cv",
        "guard_metric": "guard_pass",
        "holdout_metric": "cv_holdout",
    }
    decision, reason = decide_keep_or_revert(metric, state, cfg)
    assert decision == "revert"
    assert "jump" in reason.lower() or "leakage" in reason.lower()


def test_decide_keep_or_revert_no_improvement():
    state = LoopState(iter=5, best_metric=0.85)
    metric = IterMetric(primary=0.84, holdout=0.83, guard=1.0)
    cfg = {
        "metric_higher_is_better": True,
        "metric_revert_jump": 0.05,
        "primary_metric": "cv",
        "guard_metric": "guard_pass",
        "holdout_metric": "cv_holdout",
    }
    decision, _ = decide_keep_or_revert(metric, state, cfg)
    assert decision == "revert"


if __name__ == "__main__":
    test_metric_regex()
    test_metric_regex_negatives()
    test_meta_regex()
    test_decide_keep_or_revert_first_iter()
    test_decide_keep_or_revert_guard_fail()
    test_decide_keep_or_revert_nan()
    test_decide_keep_or_revert_unrealistic_jump()
    test_decide_keep_or_revert_no_improvement()
    print("all tests passed")
