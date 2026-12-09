"""Generated checks for attendance percentages, thresholds and capacity boundaries."""

from datetime import date
from decimal import Decimal

from hypothesis import assume, given
from hypothesis import strategies as st

from chhutti.engine.calculate import calculate_dashboard
from chhutti.engine.ledger import build_ledger
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, BucketResult, RulePack
from chhutti.engine.rules import build_custom_rule_pack

AS_OF = date(2026, 12, 14)
RULES = build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=3)


@st.composite
def totals(draw: st.DrawFn) -> tuple[int, int]:
    """Return a nonempty feasible pair of attended and counted periods."""
    counted = draw(st.integers(1, 10_000))
    return draw(st.integers(0, counted)), counted


def result_for(attended: int, counted: int, rules: RulePack = RULES) -> BucketResult:
    """Evaluate exact opening attendance using the real ledger and calculation path."""
    snapshot = AttendanceSnapshot(
        as_of=AS_OF,
        quality="exact",
        scope="aggregate",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=counted)],
    )
    ledger = build_ledger(snapshot, (), (), rules, AS_OF)
    return calculate_dashboard(ledger, rules, class_weight=3).buckets[0]


def rules_at(threshold: int) -> RulePack:
    """Configure a threshold in basis points."""
    return build_custom_rule_pack(
        minimum_pct=Decimal(threshold) / 100, scope="aggregate", lab_periods=3
    )


@given(totals(), st.sampled_from(["exact", "floor", "ceil", "half_up"]), st.integers(0, 4))
def test_percentages_stay_between_zero_and_one_hundred(
    pair: tuple[int, int], mode: str, digits: int
) -> None:
    rounding = RULES.rounding.model_copy(update={"eligibility": mode, "digits": digits})
    result = result_for(*pair, RULES.model_copy(update={"rounding": rounding}))
    for percentage in (result.raw_pct, result.eligibility_pct, result.display_pct):
        assert percentage is not None and 0 <= percentage <= 100


@given(totals(), st.integers(1, 10_000), st.integers(1, 10_000))
def test_raising_the_threshold_never_increases_safe_skips(
    pair: tuple[int, int], left: int, right: int
) -> None:
    low, high = sorted([left, right])
    lower = result_for(*pair, rules_at(low))
    higher = result_for(*pair, rules_at(high))
    assert lower.safe_skip_periods is not None and higher.safe_skip_periods is not None
    assert lower.safe_skip_classes is not None and higher.safe_skip_classes is not None
    assert lower.safe_skip_periods >= higher.safe_skip_periods
    assert lower.safe_skip_classes >= higher.safe_skip_classes
    assert lower.buffer_safe_skip_periods is not None
    assert lower.safe_skip_periods >= lower.buffer_safe_skip_periods


@given(totals(), st.integers(1, 10_000))
def test_safe_skip_count_is_the_exact_passing_boundary(
    pair: tuple[int, int], threshold: int
) -> None:
    attended, counted = pair
    assume(attended * 10_000 >= threshold * counted)
    rules = rules_at(threshold)
    baseline = result_for(attended, counted, rules)
    assert baseline.safe_skip_periods is not None
    last_passing_total = counted + baseline.safe_skip_periods
    assert attended * 10_000 >= threshold * last_passing_total
    assert attended * 10_000 < threshold * (last_passing_total + 1)
    assert result_for(attended, last_passing_total, rules).status == "compliant"
    assert result_for(attended, last_passing_total + 1, rules).status == "below_minimum"


@given(totals(), st.integers(1, 20))
def test_attending_a_class_never_lowers_the_percentage(pair: tuple[int, int], weight: int) -> None:
    attended, counted = pair
    baseline = result_for(attended, counted).raw_pct
    after = result_for(attended + weight, counted + weight).raw_pct
    assert baseline is not None and after is not None and after >= baseline


@given(totals(), st.integers(1, 20))
def test_missing_a_class_never_raises_the_percentage(pair: tuple[int, int], weight: int) -> None:
    attended, counted = pair
    baseline = result_for(attended, counted).raw_pct
    after = result_for(attended, counted + weight).raw_pct
    assert baseline is not None and after is not None and after <= baseline


@given(totals(), st.integers(0, 20))
def test_removing_approved_absences_never_lowers_the_percentage(
    pair: tuple[int, int], exclusions: int
) -> None:
    attended, counted = pair
    assume(exclusions <= counted - attended and exclusions < counted)
    baseline = result_for(attended, counted).raw_pct
    after = result_for(attended, counted - exclusions).raw_pct
    assert baseline is not None and after is not None and after >= baseline
