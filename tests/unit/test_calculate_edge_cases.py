"""Check conservative results, policy boundaries and upcoming schedule integration."""

from datetime import date, timedelta
from decimal import Decimal, localcontext
from typing import Literal

import pytest

from chhutti.engine.calculate import calculate_dashboard
from chhutti.engine.ledger import build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    PeriodRange,
    Subject,
)
from chhutti.engine.rules import build_custom_rule_pack
from chhutti.engine.schedule import Occurrence

AS_OF = date(2026, 12, 14)
RULES = build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=3)


def snapshot_for(attended: int, counted: int, od_days: int | None = None) -> AttendanceSnapshot:
    """Return complete aggregate attendance on the starting date."""
    return AttendanceSnapshot(
        as_of=AS_OF,
        quality="exact",
        scope="aggregate",
        source="synthetic",
        od_days_used=od_days,
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=counted)],
    )


def test_display_rounding_cannot_make_exact_attendance_eligible() -> None:
    ledger = build_ledger(snapshot_for(7499, 10000), (), (), RULES, AS_OF)
    (bucket,) = calculate_dashboard(ledger, RULES, safety_buffer_pp=30).buckets
    assert bucket.display_pct == Decimal("74.99")
    coarse_display = RULES.model_copy(
        update={"rounding": RULES.rounding.model_copy(update={"display_digits": 0})}
    )
    (bucket,) = calculate_dashboard(ledger, coarse_display, safety_buffer_pp=30).buckets
    assert bucket.display_pct == Decimal("75")
    assert bucket.eligibility_pct == Decimal("74.99")
    assert bucket.status == "below_minimum"
    assert bucket.buffer_threshold_pct == Decimal("100")
    assert bucket.buffer_safe_skip_periods == 0


def test_context_and_intermediate_precision_cannot_round_up_a_borderline_ratio() -> None:
    # This exact percentage is just below 74.5 and must still round down.
    scale = 10**40
    ledger = build_ledger(snapshot_for(149 * scale - 1, 200 * scale), (), (), RULES, AS_OF)
    rules = RULES.model_copy(
        update={"rounding": RULES.rounding.model_copy(update={"eligibility": "half_up"})}
    )
    with localcontext() as context:
        context.prec = 2
        (bucket,) = calculate_dashboard(ledger, rules).buckets
    assert bucket.raw_pct == Decimal("74.5")
    assert bucket.eligibility_pct == Decimal("74")
    assert bucket.status == "below_minimum"
    assert bucket.margin_periods == Decimal(-(scale + 1))


@pytest.mark.parametrize(
    ("attended", "safe_periods", "status"),
    [(770, 13, "compliant"), (756, 0, "conditional"), (640, 0, "below_minimum")],
)
def test_floor_rounded_skip_capacity_uses_the_eligibility_threshold(
    attended: int, safe_periods: int, status: str
) -> None:
    rules = build_custom_rule_pack(
        minimum_pct="75.5", scope="aggregate", lab_periods=3, condonation_minimum_pct=65
    )
    rules.rounding.eligibility = "floor"
    ledger = build_ledger(snapshot_for(attended, 1000), (), (), rules, AS_OF)
    (bucket,) = calculate_dashboard(ledger, rules, class_weight=3, safety_buffer_pp=0).buckets
    assert bucket.status == status
    assert bucket.safe_skip_periods == bucket.buffer_safe_skip_periods == safe_periods
    assert bucket.safe_skip_classes == bucket.buffer_safe_skip_classes == safe_periods // 3
    trace = next(trace for trace in bucket.traces if trace.metric == "safe_skip_periods")
    assert trace.value == safe_periods
    assert trace.inputs["rounding"] == "floor"
    assert trace.inputs["digits"] == 0


def test_ceil_rounded_capacity_can_be_unbounded() -> None:
    rules = build_custom_rule_pack(minimum_pct=1, scope="aggregate", lab_periods=3)
    rules.rounding.eligibility = "ceil"
    ledger = build_ledger(snapshot_for(1, 200), (), (), rules, AS_OF)
    (bucket,) = calculate_dashboard(ledger, rules).buckets
    assert bucket.status == "compliant"
    assert bucket.safe_skip_periods is None


@pytest.mark.parametrize(
    ("attended", "status", "fee"),
    [(64, "below_minimum", None), (65, "conditional", 2000), (75, "compliant", None)],
)
def test_condonation_starts_at_its_minimum_and_ends_at_normal_eligibility(
    attended: int, status: str, fee: int | None
) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75,
        scope="aggregate",
        lab_periods=3,
        condonation_minimum_pct=65,
        condonation_fee_inr=2000,
    )
    ledger = build_ledger(snapshot_for(attended, 100), (), (), rules, AS_OF)
    result = calculate_dashboard(ledger, rules)
    (bucket,) = result.buckets
    assert bucket.status == status
    assert result.conditional_fee_inr == fee
    assert bucket.safe_skip_periods == 0
    if fee is not None:
        (trace,) = result.traces
        assert trace.value == fee
        assert trace.rule_path == "condonation.fee_inr"


@pytest.mark.parametrize(
    ("attended", "counted", "worst_pct", "best_pct", "best_totals", "status"),
    [
        ((30, 35), (35, 42), "71.43", "100", (35, 35), "conditional"),
        ((30, 31), (42, 42), "71.43", "73.81", (31, 42), "below_minimum"),
        ((32, 45), (35, 42), "76.19", "100", (42, 42), "conditional"),
    ],
)
def test_estimated_history_reports_both_feasible_extremes(
    attended: tuple[int, int],
    counted: tuple[int, int],
    worst_pct: str,
    best_pct: str,
    best_totals: tuple[int, int],
    status: str,
) -> None:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        quality="estimate",
        scope="aggregate",
        source="synthetic",
        buckets=[
            AttendanceBucket(
                attended_range=PeriodRange(minimum=attended[0], maximum=attended[1]),
                counted_range=PeriodRange(minimum=counted[0], maximum=counted[1]),
            )
        ],
    )
    ledger = build_ledger(snapshot, (), (), RULES, AS_OF)
    result = calculate_dashboard(ledger, RULES)
    (bucket,) = result.buckets
    assert (bucket.A, bucket.T) == (attended[0], counted[1])
    assert bucket.quality == "estimate"
    assert bucket.status == result.overall_status == status
    assert bucket.worst_case_pct == Decimal(worst_pct)
    assert bucket.best_case_pct == Decimal(best_pct)
    if bucket.worst_case_pct < 75:
        assert bucket.safe_skip_periods == 0
        if status == "conditional":
            assert bucket.status_reason == (
                "short in the worst case; ask the class in-charge for exact figures"
            )
    traces = {trace.metric: trace for trace in bucket.traces}
    for metric, totals, percent in (
        ("worst_case_pct", (attended[0], counted[1]), worst_pct),
        ("best_case_pct", best_totals, best_pct),
    ):
        assert traces[metric].value == Decimal(percent)
        assert traces[metric].inputs == {"A": totals[0], "T": totals[1], "digits": 2}


def test_missing_subject_history_prevents_overall_compliance() -> None:
    rules = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    subjects = [
        Subject(id="maths", name="Maths", kind="theory"),
        Subject(id="lab", name="Lab", kind="lab"),
    ]
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        quality="exact",
        scope="per_subject",
        source="synthetic",
        buckets=[AttendanceBucket(subject_id="maths", attended_periods=40, counted_periods=45)],
    )
    ledger = build_ledger(snapshot, (), (), rules, AS_OF)
    result = calculate_dashboard(ledger, rules, subjects=subjects)
    maths, lab = result.buckets
    assert maths.status == "compliant"
    assert lab.status == lab.quality == result.overall_status == "unknown"
    assert lab.A is lab.T is lab.raw_pct is lab.margin_periods is None


def test_mixed_subject_prefix_stops_at_first_failed_class_and_respects_cutoff() -> None:
    rules = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    rules = rules.model_copy(
        update={
            "thresholds": rules.thresholds.model_copy(update={"lab_pct": Decimal(80)}),
            "rounding": rules.rounding.model_copy(update={"eligibility": "half_up"}),
            "cutoff": rules.cutoff.model_copy(update={"inclusive": False}),
        }
    )
    subjects = [
        Subject(id="maths", name="Maths", kind="theory"),
        Subject(id="lab", name="Lab", kind="lab"),
    ]
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        quality="exact",
        scope="per_subject",
        source="synthetic",
        buckets=[
            AttendanceBucket(subject_id="maths", attended_periods=30, counted_periods=36),
            AttendanceBucket(subject_id="lab", attended_periods=17, counted_periods=20),
        ],
    )
    ledger = build_ledger(snapshot, (), (), rules, AS_OF)
    first = AS_OF + timedelta(days=1)
    upcoming = [
        Occurrence("past", AS_OF, "maths", "theory", 10, "extra"),
        Occurrence("first", first, "maths", "theory", 1, "weekly"),
        Occurrence("second", first, "lab", "lab", 3, "weekly"),
        Occurrence("third", first, "maths", "theory", 1, "weekly"),
        Occurrence("cutoff", first + timedelta(days=1), "maths", "theory", 10, "extra"),
    ]
    result = calculate_dashboard(
        ledger,
        rules,
        subjects=subjects,
        upcoming_occurrences=upcoming,
        exam_cutoff_date=first + timedelta(days=1),
    )
    maths, lab = result.buckets
    assert result.overall_status == "compliant"
    assert lab.threshold_pct == Decimal(80)
    assert lab.next_class_skip_count == 0  # 17/23 rounds to 74, below 80.
    assert maths.next_class_skip_count == 2
    assert result.next_class_skip_count == result.buffer_next_class_skip_count == 1
    trace_classes = result.traces[0].inputs["upcoming"]
    assert [item.occurrence_id for item in trace_classes.occurrences] == [
        "first",
        "second",
        "third",
    ]


def test_zero_threshold_capacity_depends_only_on_schedule() -> None:
    rules = build_custom_rule_pack(minimum_pct=0, scope="aggregate", lab_periods=3)
    ledger = build_ledger(snapshot_for(0, 10), (), (), rules, AS_OF)
    upcoming = [Occurrence("lab", AS_OF + timedelta(days=1), "lab", "lab", 3, "weekly")]
    result = calculate_dashboard(ledger, rules, upcoming_occurrences=upcoming, class_weight=3)
    (bucket,) = result.buckets
    assert bucket.status == "compliant"
    assert bucket.margin_periods == Decimal(0)
    assert bucket.safe_skip_periods is bucket.safe_skip_classes is None
    assert bucket.next_class_skip_count == result.next_class_skip_count == 1
    assert bucket.buffer_next_class_skip_count == 0


@pytest.mark.parametrize(
    ("opening_days", "same_day", "approved", "cap_confirmed", "counted", "status"),
    [
        (6, True, True, True, 100, "compliant"),
        (6, False, True, True, 100, "conditional"),
        (None, True, True, True, 100, "conditional"),
        (6, True, True, False, 100, "conditional"),
        (6, False, True, False, 100, "conditional"),
        (6, True, False, True, 104, "conditional"),
        (6, False, False, True, 104, "below_minimum"),
    ],
)
def test_od_cap_uses_distinct_dates_and_current_approval(
    opening_days: int | None,
    same_day: bool,
    approved: bool,
    cap_confirmed: bool,
    counted: int,
    status: str,
) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=True
    )
    rules = rules.model_copy(
        update={
            "od": rules.od.model_copy(
                update={
                    "max_weeks_per_semester": 1,
                    "cap_basis_confirmed": cap_confirmed,
                }
            )
        }
    )
    first = AS_OF + timedelta(days=1)
    end = first if same_day else first + timedelta(days=1)
    occurrences = [
        Occurrence("lab", first, "lab", "lab", 3, "weekly"),
        Occurrence("maths", end, "maths", "theory", 1, "weekly"),
    ]
    records = [
        AttendanceRecord(
            occurrence_id=o.occurrence_id,
            date=o.date,
            subject_id=o.subject_id,
            status="od",
            approved=approved,
        )
        for o in occurrences
    ]
    ledger = build_ledger(snapshot_for(75, 100, opening_days), records, occurrences, rules, end)
    result = calculate_dashboard(ledger, rules)
    (bucket,) = result.buckets
    assert (bucket.A, bucket.T) == (75, counted)
    assert result.overall_status == status
    assert bucket.safe_skip_periods == 0
    assert result.conditional_fee_inr is None
    if approved and not cap_confirmed:
        assert bucket.status_reason == "compliant if the OD cap is confirmed"
        if not same_day:
            assert "Approved OD dates exceed the provisional semester cap." in result.warnings
    elif approved and not same_day:
        assert (
            bucket.status_reason
            == "approved OD exceeds the semester cap; ask for corrected figures"
        )


@pytest.mark.parametrize("attended", [75, 80])
def test_unconfirmed_od_cap_keeps_snapshot_exclusions(attended: int) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=True
    )
    rules.od.max_weeks_per_semester = 1
    snapshot = snapshot_for(attended, 100, 1)
    snapshot.buckets[0].excluded_od_periods = 4
    ledger = build_ledger(snapshot, (), (), rules, AS_OF)
    result = calculate_dashboard(ledger, rules)
    (bucket,) = result.buckets
    assert (bucket.A, bucket.T) == (attended, 100)
    assert bucket.status == result.overall_status == "conditional"
    assert bucket.status_reason == "compliant if the OD cap is confirmed"
    trace = next(trace for trace in bucket.traces if trace.metric == "T")
    assert trace.inputs["excluded_od_periods"] == 4
    assert trace.value == 100


@pytest.mark.parametrize("approved", [False, True])
def test_od_dependent_skips_preserve_only_a_provisional_allowance(approved: bool) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=True
    )
    day = AS_OF + timedelta(days=1)
    future = day + timedelta(days=1)
    od_class = Occurrence("od", day, "lab", "lab", 7, "weekly")
    upcoming = [
        Occurrence("one", future, "maths", "theory", 1, "weekly"),
        Occurrence("two", future, "maths", "theory", 1, "weekly"),
        Occurrence("three", future, "lab", "lab", 3, "weekly"),
    ]
    record = AttendanceRecord(
        occurrence_id="od", date=day, subject_id="lab", status="od", approved=approved
    )
    ledger = build_ledger(snapshot_for(78, 100), [record], [od_class, *upcoming], rules, day)
    result = calculate_dashboard(ledger, rules, upcoming_occurrences=upcoming)
    (bucket,) = result.buckets
    assert bucket.od_confirmation_needed
    assert bucket.threshold_met is approved
    assert bucket.threshold_met_without_provisional_od is False
    assert bucket.threshold_met_with_provisional_od is True
    assert (
        bucket.safe_skip_periods
        == bucket.next_class_skip_count
        == result.next_class_skip_count
        == 0
    )
    assert bucket.provisional_next_class_skip_count == 2


@pytest.mark.parametrize("basis", ["calendar_days", "teaching_days"])
def test_confirmed_od_does_not_exclude_snapshot_periods_twice(
    basis: Literal["calendar_days", "teaching_days"],
) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=True
    )
    rules = rules.model_copy(
        update={
            "od": rules.od.model_copy(
                update={
                    "max_weeks_per_semester": 1,
                    "cap_basis_confirmed": True,
                    "cap_basis": basis,
                }
            )
        }
    )
    snapshot = snapshot_for(75, 100, 1)
    snapshot.buckets[0].excluded_od_periods = 3
    first = AS_OF + timedelta(days=1)
    occurrence = Occurrence("lab", first, "lab", "lab", 3, "weekly")
    record = AttendanceRecord(
        occurrence_id="lab", date=first, subject_id="lab", status="od", approved=True
    )
    ledger = build_ledger(snapshot, [record], [occurrence], rules, first)
    (bucket,) = calculate_dashboard(ledger, rules, od_cap_teaching_days=2).buckets
    assert (bucket.A, bucket.T) == (75, 100)
    assert bucket.status == "compliant"
