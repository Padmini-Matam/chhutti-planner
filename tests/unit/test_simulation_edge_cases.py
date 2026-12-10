"""Recovery status, estimates, scope, and forecast boundaries."""

from datetime import date
from decimal import Decimal

import pytest

from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    LeavePlan,
    PeriodRange,
    RulePack,
    Subject,
)
from chhutti.engine.rules import build_custom_rule_pack
from chhutti.engine.schedule import Occurrence
from chhutti.engine.simulate import recovery_date, simulate_leave

AS_OF = date(2026, 12, 11)
MONDAY = date(2026, 12, 14)
TUESDAY = date(2026, 12, 15)
WEDNESDAY = date(2026, 12, 16)
THURSDAY = date(2026, 12, 17)
AGGREGATE = build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=3)
SCHEDULE = [
    Occurrence("m14", MONDAY, "maths", "theory", 1, "weekly"),
    Occurrence("l15", TUESDAY, "lab", "lab", 3, "weekly"),
    Occurrence("m16", WEDNESDAY, "maths", "theory", 1, "weekly"),
]
SUBJECTS = [
    Subject(id="maths", name="Maths", kind="theory"),
    Subject(id="lab", name="Lab", kind="lab"),
]


def totals(rules: RulePack, attended: int, counted: int) -> LedgerResult:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=counted)],
    )
    return build_ledger(snapshot, (), (), rules, AS_OF)


def leave(start: date, end: date) -> LeavePlan:
    return LeavePlan(id="leave", start_date=start, end_date=end, leave_type="personal")


@pytest.mark.parametrize(
    ("start", "message"),
    [
        (date(2026, 12, 10), "evaluation date"),
        (AS_OF, "evaluation date"),
        (THURSDAY, "exam cutoff"),
    ],
)
def test_leave_must_start_in_the_future_and_within_cutoff(start: date, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        simulate_leave(
            totals(AGGREGATE, 75, 100), SCHEDULE, AGGREGATE, leave(start, start), AS_OF, WEDNESDAY
        )


def test_leave_may_extend_past_an_exclusive_cutoff() -> None:
    rules = AGGREGATE.model_copy(
        update={"cutoff": AGGREGATE.cutoff.model_copy(update={"inclusive": False})},
    )
    ledger = totals(rules, 75, 100)
    result = simulate_leave(ledger, SCHEDULE, rules, leave(TUESDAY, THURSDAY), AS_OF, WEDNESDAY)
    (bucket,) = result.projected.buckets
    assert (bucket.A, bucket.T) == (76, 104)
    assert [item.date for item in result.missed_occurrences] == [TUESDAY]
    with pytest.raises(ValueError, match="exam cutoff"):
        simulate_leave(ledger, SCHEDULE, rules, leave(WEDNESDAY, THURSDAY), AS_OF, WEDNESDAY)


def test_recovery_can_start_with_known_zero_history() -> None:
    result = recovery_date(totals(AGGREGATE, 0, 0), SCHEDULE, AGGREGATE, AS_OF, WEDNESDAY)
    assert result.status == "found" and result.date == MONDAY
    assert result.trace.inputs["ending_totals"] == {"aggregate": (1, 1)}


def test_passing_baseline_has_no_recovery_date() -> None:
    result = recovery_date(totals(AGGREGATE, 75, 100), SCHEDULE, AGGREGATE, AS_OF, WEDNESDAY)
    assert result.status == "already passing" and result.date is None
    assert result.requirements[0].required_periods == 0


def test_hundred_percent_with_an_absence_is_impossible() -> None:
    rules = build_custom_rule_pack(minimum_pct=100, scope="aggregate", lab_periods=3)
    result = recovery_date(totals(rules, 99, 100), SCHEDULE, rules, AS_OF, WEDNESDAY)
    assert result.status == "impossible" and result.date is None
    (requirement,) = result.requirements
    assert requirement.required_periods is None
    assert "No finite number" in requirement.trace.formula


def test_recovery_obeys_eligibility_rounding() -> None:
    rounded = AGGREGATE.model_copy(
        update={"rounding": AGGREGATE.rounding.model_copy(update={"eligibility": "half_up"})},
    )
    # 73/98 first rounds to 74, 74/99 rounds to 75, and 77/102 first passes exactly.
    assert (
        recovery_date(totals(rounded, 73, 98), SCHEDULE, rounded, AS_OF, WEDNESDAY).date == MONDAY
    )
    exact = recovery_date(totals(AGGREGATE, 73, 98), SCHEDULE, AGGREGATE, AS_OF, WEDNESDAY)
    assert exact.date == TUESDAY
    assert exact.requirements[0].required_periods == 2


def test_recovery_cannot_use_another_subjects_periods() -> None:
    rules = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="per_subject",
        quality="exact",
        source="synthetic",
        buckets=[
            AttendanceBucket(subject_id="maths", attended_periods=10, counted_periods=10),
            AttendanceBucket(subject_id="lab", attended_periods=5, counted_periods=7),
        ],
    )
    ledger = build_ledger(snapshot, (), SCHEDULE, rules, AS_OF)
    result = recovery_date(ledger, reversed(SCHEDULE), rules, AS_OF, WEDNESDAY, subjects=SUBJECTS)
    assert result.date == TUESDAY
    assert [(item.bucket_id, item.required_periods) for item in result.requirements] == [
        ("maths", 0),
        ("lab", 1),
    ]
    assert result.trace.inputs["ending_totals"] == {"maths": (11, 11), "lab": (8, 10)}
    forecast = simulate_leave(
        ledger,
        SCHEDULE,
        rules,
        leave(TUESDAY, TUESDAY),
        AS_OF,
        WEDNESDAY,
        subjects=SUBJECTS,
    )
    maths, lab = forecast.projected.buckets
    assert (maths.A, maths.T, maths.status) == (12, 12, "compliant")
    assert (lab.A, lab.T, lab.status) == (5, 10, "below_minimum")
    assert forecast.projected.overall_status == "below_minimum"


def test_estimated_forecast_and_recovery_remain_estimated() -> None:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="aggregate",
        quality="estimate",
        source="synthetic",
        buckets=[
            AttendanceBucket(
                attended_range=PeriodRange(minimum=5, maximum=7),
                counted_range=PeriodRange(minimum=8, maximum=9),
            )
        ],
    )
    ledger = build_ledger(snapshot, (), SCHEDULE, AGGREGATE, AS_OF)
    result = simulate_leave(ledger, SCHEDULE, AGGREGATE, leave(MONDAY, MONDAY), AS_OF, WEDNESDAY)
    (bucket,) = result.projected.buckets
    assert (bucket.A, bucket.T, bucket.quality) == (9, 14, "estimate")
    assert bucket.worst_case_pct == Decimal("64.29")
    assert bucket.best_case_pct == Decimal("84.62")
    assert any("worst-case" in warning for warning in result.warnings)
    assert result.recovery is not None
    assert "worst-case" in result.recovery.reason
    assert result.recovery.requirements[0].required_periods == 6
    assert any("worst-case" in a for a in result.recovery.requirements[0].trace.assumptions)


def test_unknown_history_stays_unknown_with_future_attendance() -> None:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="aggregate",
        quality="unknown",
        source="synthetic",
        buckets=[AttendanceBucket()],
    )
    ledger = build_ledger(snapshot, (), SCHEDULE, AGGREGATE, AS_OF)
    result = simulate_leave(ledger, SCHEDULE, AGGREGATE, leave(MONDAY, MONDAY), AS_OF, WEDNESDAY)
    (bucket,) = result.projected.buckets
    assert bucket.A is bucket.T is bucket.display_pct is None
    assert bucket.quality == result.projected.overall_status == "unknown"
    assert result.bucket_changes[0].attended_periods == 4
    assert result.bucket_changes[0].percentage_points is None
    assert result.recovery is not None and result.recovery.status == "unknown"
    assert result.recovery.requirements[0].required_periods is None
