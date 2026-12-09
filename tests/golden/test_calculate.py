"""Attendance calculations with hand-calculated expected results."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.calculate import calculate_dashboard
from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, RulePack, Subject
from chhutti.engine.schedule import Occurrence

PACK_DIR = Path(__file__).resolve().parents[2] / "rule_packs"
AS_OF = date(2026, 12, 14)


@pytest.fixture
def stanley() -> RulePack:
    return load_rule_pack(PACK_DIR / "stanley-ou-2023.yaml")


def ledger_for(rules: RulePack, *buckets: AttendanceBucket) -> LedgerResult:
    """Use opening attendance on the evaluation day without later records."""
    snapshot = AttendanceSnapshot(
        as_of=AS_OF, quality="exact", source="synthetic", scope=rules.scope, buckets=list(buckets)
    )
    return build_ledger(snapshot, (), (), rules, AS_OF)


def test_stanley_headroom_lab_equivalent_and_buffer(stanley: RulePack) -> None:
    # At 75%, 27 periods are required. Four missed periods use all 3 periods of headroom.
    # At 77%, 27.72 periods are required, and 30/38 passes while 30/39 does not.
    ledger = ledger_for(stanley, AttendanceBucket(attended_periods=30, counted_periods=36))
    result = calculate_dashboard(ledger, stanley, class_weight=3, class_label="three-period lab")
    (bucket,) = result.buckets
    assert bucket.display_pct == Decimal("83.33")
    assert result.overall_status == bucket.status == "compliant"
    assert bucket.margin_periods == Decimal("3")
    assert bucket.safe_skip_periods == 4
    assert bucket.class_label == "three-period lab"
    assert bucket.margin_classes == Decimal("1")
    assert bucket.safe_skip_classes == 1
    assert bucket.buffer_threshold_pct == Decimal("77")
    assert bucket.buffer_margin_periods == Decimal("2.28")
    assert bucket.buffer_margin_classes == Decimal("0.76")
    assert bucket.buffer_safe_skip_periods == 2
    assert bucket.buffer_safe_skip_classes == 0
    traces = {trace.metric: trace for trace in bucket.traces}
    for metric in (
        "A",
        "T",
        "raw_pct",
        "eligibility_pct",
        "display_pct",
        "threshold_pct",
        "class_weight",
        "margin_periods",
        "margin_classes",
        "safe_skip_periods",
        "safe_skip_classes",
        "buffer_threshold_pct",
        "buffer_margin_periods",
        "buffer_margin_classes",
        "buffer_safe_skip_periods",
        "buffer_safe_skip_classes",
    ):
        trace = traces[metric]
        assert trace.value == getattr(bucket, metric)
        assert trace.formula and trace.rule_path and trace.source
    assert traces["safe_skip_classes"].inputs["w"] == 3


def test_per_subject_failure_despite_passing_combined_attendance() -> None:
    rules = load_rule_pack(PACK_DIR / "per-subject-example.yaml")
    subjects = [
        Subject(id="maths", name="Maths", kind="theory"),
        Subject(id="lab", name="Lab", kind="lab"),
    ]
    ledger = ledger_for(
        rules,
        AttendanceBucket(subject_id="maths", attended_periods=40, counted_periods=45),
        AttendanceBucket(subject_id="lab", attended_periods=20, counted_periods=30),
    )
    result = calculate_dashboard(ledger, rules, subjects=subjects)
    maths, lab = result.buckets
    assert maths.display_pct == Decimal("88.89")
    assert maths.safe_skip_periods == 8
    assert maths.status == "compliant"
    assert lab.display_pct == Decimal("66.67")
    assert lab.margin_periods == Decimal("-2.5")
    assert lab.safe_skip_periods == 0
    assert result.overall_status == lab.status == "below_minimum"
    assert result.conditional_fee_inr is None


def test_empty_history_is_unknown(stanley: RulePack) -> None:
    ledger = ledger_for(stanley, AttendanceBucket(attended_periods=0, counted_periods=0))
    result = calculate_dashboard(ledger, stanley, upcoming_occurrences=[])
    (bucket,) = result.buckets
    assert result.overall_status == bucket.status == "unknown"
    assert bucket.T == 0
    assert bucket.raw_pct is bucket.eligibility_pct is bucket.display_pct is None
    assert bucket.margin_periods is bucket.safe_skip_periods is bucket.next_class_skip_count is None


def test_eligibility_rounding_and_next_missed_class(stanley: RulePack) -> None:
    ledger = ledger_for(stanley, AttendanceBucket(attended_periods=149, counted_periods=200))
    rounded = stanley.model_copy(
        update={"rounding": stanley.rounding.model_copy(update={"eligibility": "half_up"})}
    )
    upcoming = [Occurrence("next-class", date(2026, 12, 15), "maths", "theory", 1, "weekly")]
    rounded_result = calculate_dashboard(ledger, rounded, upcoming_occurrences=upcoming)
    (bucket,) = rounded_result.buckets
    assert bucket.raw_pct == Decimal("74.5")
    assert bucket.eligibility_pct == Decimal("75")
    assert bucket.status == "compliant"
    assert bucket.margin_periods == Decimal("-1")
    # 149/201 is 74.13% and rounds down to 74 for eligibility.
    assert bucket.next_class_skip_count == rounded_result.next_class_skip_count == 0
    one_missed = ledger_for(stanley, AttendanceBucket(attended_periods=149, counted_periods=201))
    (after,) = calculate_dashboard(one_missed, rounded).buckets
    assert after.display_pct == Decimal("74.13")
    assert after.eligibility_pct == Decimal("74")
    (exact,) = calculate_dashboard(ledger, stanley).buckets
    assert exact.eligibility_pct == Decimal("74.5")
    assert exact.status == "conditional"
