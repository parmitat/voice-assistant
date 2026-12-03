"""Out-of-sample evaluation: the engine is scored on hand-written transcripts
it was never tuned on. Floors are the measured baseline (precision 0.94,
recall 0.76 at commit time) and act as regression guards, not targets."""

from evaluation.holdout import HOLDOUT
from evaluation.metrics import evaluate_holdout

PRECISION_FLOOR = 0.90
RECALL_FLOOR = 0.70


def test_holdout_is_out_of_sample_and_labelled():
    assert len(HOLDOUT) >= 30
    assert all(case["call_id"].startswith("HOLDOUT-") and "labels" in case for case in HOLDOUT)


def test_holdout_metrics_meet_regression_floors():
    report = evaluate_holdout()
    assert report["precision"] >= PRECISION_FLOOR, report["errors"]
    assert report["recall"] >= RECALL_FLOOR, report["errors"]
