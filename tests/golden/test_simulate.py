"""Hand-checked December leave and recovery under the Stanley preset."""

from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest

from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    LeavePlan,
    RulePack,
    Semester,
    Slot,
    Subject,
    Timetable,
)
from chhutti.engine.schedule import Occurrence, expand_schedule
from chhutti.engine.simulate import recovery_date, simulate_leave

AS_OF = date(2026, 12, 11)
CUTOFF = date(2026, 12, 31)


@pytest.fixture
def semester() -> tuple[RulePack, tuple[Occurrence, ...]]:
    rules = load_rule_pack(
        Path(__file__).resolve().parents[2] / "rule_packs" / "stanley-ou-2023.yaml"
    )
    term = Semester(
        id="dec",
        label="December 2026",
        start_date=date(2026, 12, 1),
        end_date=CUTOFF,
        exam_cutoff_date=CUTOFF,
        rule_pack_id=rules.id,
        rule_pack_version=rules.version,
    )
    timetable = Timetable(
        schema_version=1,
        id="timetable",
        revision=1,
        semester_id=term.id,
        subjects=[
            Subject(id="maths", name="Maths", kind="theory"),
            Subject(id="lab", name="DBMS Lab", kind="lab"),
            Subject(id="english", name="English", kind="theory"),
        ],
        slots=[
            Slot(
                id=f"slot-{weekday}",
                subject_id=subject,
                weekday=weekday,
                start_time=time(9),
                end_time=time(9 + periods),
                periods=periods,
            )
            for weekday, subject, periods in (
                (0, "maths", 1),
                (1, "lab", 3),
                (2, "maths", 1),
                (3, "english", 1),
                (4, "maths", 1),
            )
        ],
    )
    schedule = expand_schedule(term, timetable, rules, date(2026, 12, 12), CUTOFF)
    assert sum(item.weight for item in schedule) == 20
    return rules, schedule


def opening(rules: RulePack, attended: int = 60) -> LedgerResult:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=76)],
    )
    return build_ledger(snapshot, (), (), rules, AS_OF)


def leave(start: int, end: int) -> LeavePlan:
    return LeavePlan(
        id="leave",
        start_date=date(2026, 12, start),
        end_date=date(2026, 12, end),
        leave_type="personal",
    )


def test_one_week_leave(semester: tuple[RulePack, tuple[Occurrence, ...]]) -> None:
    rules, schedule = semester
    result = simulate_leave(opening(rules), schedule, rules, leave(21, 25), AS_OF, CUTOFF)
    (baseline,) = result.baseline.buckets
    assert (baseline.A, baseline.T, baseline.display_pct) == (60, 76, Decimal("78.95"))
    (projected,) = result.projected.buckets
    assert (projected.A, projected.T, projected.display_pct) == (73, 96, Decimal("76.04"))
    assert result.projected.overall_status == "compliant"
    assert result.projected.evaluated_at == CUTOFF
    assert [(item.date, item.subject_id, item.periods) for item in result.missed_occurrences] == [
        (date(2026, 12, 21), "maths", 1),
        (date(2026, 12, 22), "lab", 3),
        (date(2026, 12, 23), "maths", 1),
        (date(2026, 12, 24), "english", 1),
        (date(2026, 12, 25), "maths", 1),
    ]
    assert [trace.value for trace in result.traces] == [1, 3, 1, 1, 1]
    (change,) = result.bucket_changes
    assert (change.attended_periods, change.counted_periods, change.percentage_points) == (
        13,
        20,
        Decimal("-2.91"),
    )
    assert {trace.metric: trace.value for trace in change.traces} == {
        "attended_periods": 13,
        "counted_periods": 20,
        "percentage_points": Decimal("-2.91"),
    }
    traces = {trace.metric: trace for trace in projected.traces}
    assert traces["A"].inputs["baseline_A"] == 60
    assert traces["A"].inputs["attended_future_weight"] == 13
    assert traces["T"].inputs["counted_future_weight"] == 20
    assert result.recovery_date == date(2026, 12, 29)


def test_two_weeks_leave_and_no_recovery(semester: tuple[RulePack, tuple[Occurrence, ...]]) -> None:
    rules, schedule = semester
    result = simulate_leave(opening(rules), schedule, rules, leave(14, 25), AS_OF, CUTOFF)
    (projected,) = result.projected.buckets
    assert (projected.A, projected.T, projected.display_pct) == (66, 96, Decimal("68.75"))
    assert sum(item.periods for item in result.missed_occurrences) == 14
    assert result.projected.overall_status == "conditional"
    assert result.projected.conditional_fee_inr == 2000
    assert result.recovery is not None
    assert result.recovery.status == "not before cutoff"
    assert result.recovery.date is None
    assert result.recovery.requirements_as_of == CUTOFF
    (requirement,) = result.recovery.requirements
    assert requirement.required_periods == requirement.trace.value == 24
    assert requirement.trace.inputs == {"A": 66, "T": 96, "threshold_pct": 75, "as_of": CUTOFF}


def test_attend_until_then_leave(semester: tuple[RulePack, tuple[Occurrence, ...]]) -> None:
    rules, schedule = semester
    result = simulate_leave(
        opening(rules),
        schedule,
        rules,
        leave(21, 31),
        AS_OF,
        CUTOFF,
        attend_until_date=date(2026, 12, 18),
    )
    (projected,) = result.projected.buckets
    assert (projected.A, projected.T, projected.display_pct) == (67, 96, Decimal("69.79"))
    assert sum(item.periods for item in result.missed_occurrences) == 13
    assert result.projected.overall_status == "conditional"
    assert not result.pre_leave_missed_occurrences

    earlier_plan = leave(21, 31)
    earlier_plan.attend_until_date = date(2026, 12, 16)
    earlier = simulate_leave(opening(rules), schedule, rules, earlier_plan, AS_OF, CUTOFF)
    (earlier_bucket,) = earlier.projected.buckets
    assert (earlier_bucket.A, earlier_bucket.T, earlier_bucket.display_pct) == (
        65,
        96,
        Decimal("67.71"),
    )
    assert earlier.missed_occurrences == result.missed_occurrences
    assert [(item.date, item.periods) for item in earlier.pre_leave_missed_occurrences] == [
        (date(2026, 12, 17), 1),
        (date(2026, 12, 18), 1),
    ]
    assert [trace.value for trace in earlier.traces[:2]] == [1, 1]
    assert any("after attend-until" in warning for warning in earlier.warnings)


def test_first_recovery_date_without_leave(
    semester: tuple[RulePack, tuple[Occurrence, ...]],
) -> None:
    rules, schedule = semester
    result = recovery_date(opening(rules, 55), schedule, rules, AS_OF, CUTOFF)
    assert result.status == "found"
    assert result.date == date(2026, 12, 21)
    assert result.trace.inputs["ending_totals"] == {"aggregate": (63, 84)}
    (requirement,) = result.requirements
    assert requirement.required_periods == 8


@pytest.mark.parametrize(
    ("attended", "status", "required"),
    [
        (90, "already passing", 0),
        (74, "not before cutoff", 4),
    ],
)
def test_recovery_after_cutoff_uses_opening_compliance(
    semester: tuple[RulePack, tuple[Occurrence, ...]],
    attended: int,
    status: str,
    required: int,
) -> None:
    rules, schedule = semester
    snapshot = AttendanceSnapshot(
        as_of=CUTOFF,
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=100)],
    )
    evaluated_at = date(2027, 1, 1)
    ledger = build_ledger(snapshot, (), schedule, rules, evaluated_at)
    result = recovery_date(ledger, schedule, rules, evaluated_at, CUTOFF)

    assert result.status == status
    assert result.date is None
    assert result.requirements_as_of == evaluated_at
    assert result.requirements[0].required_periods == required
    assert result.trace.inputs["ending_totals"] == {"aggregate": (attended, 100)}
    assert not result.trace.inputs["attended_occurrences"].occurrences


def test_attend_until_overlap_is_rejected(
    semester: tuple[RulePack, tuple[Occurrence, ...]],
) -> None:
    rules, schedule = semester
    with pytest.raises(ValueError, match="attend_until_date must be before start_date"):
        simulate_leave(
            opening(rules),
            schedule,
            rules,
            leave(21, 31),
            AS_OF,
            CUTOFF,
            attend_until_date=date(2026, 12, 21),
        )
