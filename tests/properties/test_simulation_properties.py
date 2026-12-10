"""Forecast and recovery invariants over dated, weighted schedules."""

from datetime import date, timedelta
from fractions import Fraction

from hypothesis import given
from hypothesis import strategies as st

from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, LeavePlan, RulePack
from chhutti.engine.rules import build_custom_rule_pack
from chhutti.engine.schedule import Occurrence
from chhutti.engine.simulate import recovery_date, simulate_leave

AS_OF = date(2026, 12, 1)
RULES = build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=3)


def day(offset: int) -> date:
    return AS_OF + timedelta(days=offset)


def calendar(weights: list[int], offset: int = 2) -> list[Occurrence]:
    return [
        Occurrence(f"class-{index}", day(index), "maths", "theory", weight, "weekly")
        for index, weight in enumerate(weights, offset)
        if weight
    ]


def opening(attended: int, counted: int, rules: RulePack = RULES) -> LedgerResult:
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=counted)],
    )
    return build_ledger(snapshot, (), (), rules, AS_OF)


def leave(start: int, end: int, horizon: date | None = None) -> LeavePlan:
    return LeavePlan(
        id="leave",
        start_date=day(start),
        end_date=day(end),
        leave_type="personal",
        horizon_date=horizon,
    )


weights_for_week = st.lists(st.integers(0, 5), min_size=7, max_size=7)


@given(weights_for_week, st.integers(0, 50), st.integers(0, 2), st.integers(0, 2))
def test_more_leave_can_only_reduce_projected_attendance(
    weights: list[int], attended: int, earlier: int, later: int
) -> None:
    schedule = calendar(weights)
    ledger = opening(attended, 50)
    before = ledger.buckets[0].record_counted_periods
    no_leave = simulate_leave(ledger, schedule, RULES, leave(1, 1), AS_OF, day(8))
    shorter = simulate_leave(ledger, schedule, RULES, leave(4, 6), AS_OF, day(8))
    longer = simulate_leave(ledger, schedule, RULES, leave(4 - earlier, 6 + later), AS_OF, day(8))
    original, short, long = (result.projected.buckets[0] for result in (no_leave, shorter, longer))
    assert long.T == short.T == original.T
    assert long.A is not None and short.A is not None and original.A is not None
    assert long.A <= short.A <= original.A
    assert long.raw_pct is not None and short.raw_pct is not None and original.raw_pct is not None
    assert long.raw_pct <= short.raw_pct <= original.raw_pct
    assert ledger.buckets[0].worst_case_totals == (attended, 50)
    assert ledger.buckets[0].record_counted_periods == before


@given(weights_for_week, st.integers(0, 74), st.booleans())
def test_recovery_passes_and_the_previous_teaching_day_does_not(
    weights: list[int], attended: int, rounded: bool
) -> None:
    rules = RULES
    if rounded:
        rules = RULES.model_copy(
            update={"rounding": RULES.rounding.model_copy(update={"eligibility": "half_up"})},
        )
    schedule = calendar(weights)
    result = recovery_date(opening(attended, 100, rules), schedule, rules, AS_OF, day(8))
    # Whole-percent half-up rounds to at least 75 exactly when the raw ratio is at least 74.5%.
    threshold = Fraction(149, 200) if rounded else Fraction(3, 4)
    assert Fraction(attended, 100) < threshold
    added = 0
    for occurrence in schedule:
        previous = Fraction(attended + added, 100 + added)
        added += occurrence.weight
        if Fraction(attended + added, 100 + added) >= threshold:
            assert result.status == "found" and result.date == occurrence.date
            assert previous < threshold
            break
    else:
        assert result.status == "not before cutoff"
        assert result.date is None


@given(weights_for_week, weights_for_week, st.integers(0, 50))
def test_schedule_after_the_horizon_has_no_effect(
    weights: list[int], later_weights: list[int], attended: int
) -> None:
    ledger = opening(attended, 50)
    horizon = day(8)
    plan = leave(3, 5, horizon)
    schedule = calendar(weights)
    bounded = simulate_leave(ledger, schedule, RULES, plan, AS_OF, day(20))
    extended = simulate_leave(
        ledger, [*schedule, *calendar(later_weights, 9)], RULES, plan, AS_OF, day(20)
    )
    assert extended == bounded
