"""Evaluate attendance ledgers against an explicit rule pack and teaching schedule."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Context, Decimal
from fractions import Fraction
from math import ceil

from chhutti.engine.ledger import LedgerBucket, LedgerResult, od_day_cap
from chhutti.engine.models import (
    BucketResult,
    CalculationTrace,
    DashboardResult,
    RoundingRules,
    RulePack,
    Subject,
)
from chhutti.engine.rules import occurrence_weight, round_for_eligibility, threshold_for_kind
from chhutti.engine.schedule import Occurrence, ScheduledClassList


@dataclass(frozen=True)
class _ODPolicy:
    approved_condition: str | None = None
    possible_unapproved: bool = False
    warnings: tuple[str, ...] = ()


def _od_policy(ledger: LedgerResult, rules: RulePack, teaching_day_cap: int | None) -> _ODPolicy:
    approved, unapproved = ledger.approved_od_dates, ledger.unapproved_od_dates
    if not rules.od.enabled:
        return _ODPolicy()

    warnings = []
    if unapproved:
        warnings.append("Unapproved OD is counted as absence pending approval.")
    policy = rules.od
    weeks = policy.max_weeks_per_semester
    cap = od_day_cap(policy, teaching_day_cap)

    opening_days = ledger.opening_od_days_used
    approved_days = (opening_days or 0) + len(approved)
    if not policy.cap_basis_confirmed:
        condition = "compliant if the OD cap is confirmed"
        if cap is not None and approved_days > cap:
            warnings.append("Approved OD dates exceed the provisional semester cap.")
    elif cap is not None and approved_days > cap:
        condition = "approved OD exceeds the semester cap; ask for corrected figures"
    elif weeks is not None and (cap is None or opening_days is None):
        condition = "compliant if the OD cap and prior usage are confirmed"
    else:
        condition = None

    pending_fits = (
        not policy.cap_basis_confirmed
        or cap is None
        or (opening_days or 0) + len(approved | unapproved) <= cap
    )
    if unapproved and not pending_fits:
        warnings.append("The full set of current OD dates would exceed the semester cap.")
    return _ODPolicy(condition, pending_fits, tuple(warnings))


def _comparison_pct(raw: Fraction, rules: RulePack) -> Fraction | Decimal:
    rounding = rules.rounding
    if rounding.eligibility == "exact":
        return raw
    return round_for_eligibility(raw, rounding.eligibility, rounding.digits)


def passes_threshold(attended: int, counted: int, threshold: Decimal, rules: RulePack) -> bool:
    """Check a nonempty attendance ratio with the rule's eligibility rounding."""
    return counted > 0 and _comparison_pct(Fraction(100 * attended, counted), rules) >= threshold


def eligibility_trace_percentage(
    attended: int, counted: int, rules: RulePack, thresholds: Sequence[Decimal]
) -> str:
    """Describe the exact ratio and the percentage used for eligibility.

    Increase decimal precision when a rounded approximation would obscure a
    comparison. For exceptionally close values, give the exact relationship
    instead of a long string of decimal digits.
    """
    raw = Fraction(100 * attended, counted)
    ratio = f"{attended}/{counted}"

    def percentage(value: Decimal) -> str:
        formatted = format(value, "f")
        return f"{formatted.rstrip('0').rstrip('.') if '.' in formatted else formatted}%"

    eligibility = _comparison_pct(raw, rules)
    if isinstance(eligibility, Decimal):
        return f"{ratio} → {percentage(eligibility)}"

    def relationship(value: Fraction | Decimal, threshold: Decimal) -> str:
        if value == threshold:
            return "="
        return "<" if value < threshold else ">"

    for digits in range(max(2, rules.rounding.display_digits), 13):
        rounded = round_for_eligibility(raw, "half_up", digits)
        if all(
            relationship(raw, threshold) == relationship(rounded, threshold)
            for threshold in thresholds
        ):
            sign = "=" if raw == rounded else "≈"
            return f"{ratio} {sign} {percentage(rounded)}"
    comparisons = ", ".join(
        f"{relationship(raw, threshold)} {percentage(threshold)}"
        for threshold in thresholds
        if relationship(raw, threshold) != relationship(rounded, threshold)
    )
    return f"{ratio} ({comparisons})"


def _finite_decimal(value: Fraction) -> Decimal:
    # A terminating ratio needs at most this many decimal places after scaling away
    # the denominator's factors of 2 and 5.
    numerator = Decimal(value.numerator)
    precision = len(numerator.as_tuple().digits) + value.denominator.bit_length()
    return Context(prec=precision).divide(numerator, value.denominator)


@dataclass(frozen=True)
class _Capacity:
    margin: Decimal | None = None
    class_margin: Decimal | None = None
    periods: int | None = None
    classes: int | None = None


def _safe_skip_periods(
    attended: int, counted: int, threshold: Decimal, rules: RulePack
) -> int | None:
    if threshold == 0:
        return None
    if rules.rounding.eligibility == "exact":
        return max(0, (100 * attended / Fraction(threshold) - counted) // 1)
    if not passes_threshold(attended, counted, threshold, rules):
        return 0
    if rules.rounding.eligibility == "ceil" and Fraction(threshold) <= Fraction(
        1, 10**rules.rounding.digits
    ):
        # A positive percentage always rounds up to at least one rounding increment.
        return None

    # Additional absences can only lower eligibility. Bracket the first failure,
    # then find the last passing count using the same comparison as the status.
    low, high = 0, 1
    while passes_threshold(attended, counted + high, threshold, rules):
        low, high = high, high * 2
    while high - low > 1:
        middle = (low + high) // 2
        if passes_threshold(attended, counted + middle, threshold, rules):
            low = middle
        else:
            high = middle
    return low


def _capacity(
    totals: tuple[int, int] | None, threshold: Decimal, weight: int | None, rules: RulePack
) -> _Capacity:
    if totals is None or totals[1] == 0:
        return _Capacity()
    attended, counted = totals
    p = Fraction(threshold) / 100
    margin = attended - p * counted
    class_margin = None if weight is None else round_for_eligibility(margin / weight, "exact", 0)
    periods = _safe_skip_periods(attended, counted, threshold, rules)
    return _Capacity(
        _finite_decimal(margin),
        class_margin,
        periods,
        None if weight is None or periods is None else periods // weight,
    )


@dataclass(frozen=True)
class _TraceSource:
    source: str
    assumptions: tuple[str, ...] = ()

    def trace(
        self,
        metric: str,
        value: Decimal | int | None,
        formula: str,
        units: str,
        rule_path: str,
        inputs: dict[str, object],
    ) -> CalculationTrace:
        return CalculationTrace(
            metric=metric,
            formula=formula,
            inputs=inputs,
            units=units,
            rule_path=rule_path,
            source=self.source,
            assumptions=list(self.assumptions),
            value=value,
        )


def _capacity_traces(
    source: _TraceSource,
    capacity: _Capacity,
    threshold: Decimal,
    threshold_path: str,
    inputs: dict[str, object],
    rounding: RoundingRules,
    *,
    buffered: bool = False,
) -> list[CalculationTrace]:
    prefix = "buffer_" if buffered else ""
    inputs = {**inputs, "threshold_pct": threshold}
    period_formula = "max(0, floor(A / p - T)), p > 0"
    class_formula = "max(0, floor((A / p - T) / w)), p > 0"
    if rounding.eligibility != "exact":
        period_formula = (
            "Largest n >= 0 with round(100 * A / (T + n)) >= threshold_pct, or 0 if already short"
        )
        class_formula = "floor(safe_skip_periods / w)"
    metrics = [
        ("margin_periods", capacity.margin, "A - (threshold_pct / 100) * T", "weighted periods"),
        (
            "safe_skip_periods",
            capacity.periods,
            period_formula,
            "weighted periods",
        ),
    ]
    if inputs["w"] is not None:
        metrics.extend(
            [
                ("margin_classes", capacity.class_margin, "(A - p*T) / w", "class equivalents"),
                (
                    "safe_skip_classes",
                    capacity.classes,
                    class_formula,
                    "classes",
                ),
            ]
        )
    inputs.update(
        p=_finite_decimal(Fraction(threshold) / 100),
        rounding=rounding.eligibility,
        digits=rounding.digits,
    )
    return [
        source.trace(prefix + name, value, formula, units, threshold_path, inputs.copy())
        for name, value, formula, units in metrics
    ]


def _calculate_bucket(
    bucket: LedgerBucket,
    rules: RulePack,
    subject: Subject | None,
    buffer: Decimal,
    weight: int | None,
    label: str | None,
    od: _ODPolicy,
    warnings: list[str],
) -> BucketResult:
    bucket_id = "aggregate" if subject is None else subject.id
    threshold_path = (
        "thresholds.aggregate_pct" if subject is None else f"thresholds.{subject.kind}_pct"
    )
    threshold = (
        rules.thresholds.aggregate_pct
        if subject is None
        else threshold_for_kind(rules, subject.kind)
    )
    if threshold is None:
        raise ValueError(f"missing attendance rule: {threshold_path}")
    buffer_threshold = _finite_decimal(min(Fraction(100), Fraction(threshold) + Fraction(buffer)))

    totals = bucket.worst_case_totals
    attended, counted = totals if totals is not None else (None, None)
    estimated = bucket.quality == "estimate"
    od_condition = od.approved_condition if bucket.excluded_od_periods else None
    assumptions = list(rules.assumptions)
    if estimated:
        assumptions.append("Skip advice uses the ledger's worst feasible attendance totals.")
        warnings.append(f"{bucket_id}: attendance results are estimates.")
    if bucket.unknown_records:
        assumptions.append(
            "Unresolved classes count as missed in the worst case and attended in the best case."
        )
    if od_condition:
        assumptions.append("Uses the ledger totals with approved OD periods excluded.")
    if bucket.unapproved_od_periods:
        assumptions.append("Counts unapproved OD as absence.")
    source = _TraceSource(f"{rules.id} v{rules.version} and attendance ledger", tuple(assumptions))
    raw = Fraction(100 * attended, counted) if attended is not None and counted else None
    eligibility = _comparison_pct(raw, rules) if raw is not None else None
    raw_pct = round_for_eligibility(raw, "exact", 0) if raw is not None else None
    eligibility_pct = raw_pct if isinstance(eligibility, Fraction) else eligibility
    display_digits = rules.rounding.display_digits
    display_pct = round_for_eligibility(raw, "half_up", display_digits) if raw is not None else None
    best_totals = bucket.best_case_totals
    best_raw = (
        Fraction(100 * best_totals[0], best_totals[1])
        if best_totals is not None and best_totals[1] > 0
        else None
    )
    worst_pct = display_pct if estimated else None
    best_pct = (
        round_for_eligibility(best_raw, "half_up", display_digits) if best_raw is not None else None
    )
    opening = bucket.opening
    unrecorded_only_count = (
        bucket.unknown_records
        if bucket.unknown_records
        and opening is not None
        and opening.attended_periods is not None
        and opening.counted_periods is not None
        and opening.attended_range is None
        and opening.counted_range is None
        and bucket.opening_worst_case is None
        else None
    )
    passes = eligibility is not None and eligibility >= threshold
    minimum = rules.condonation.minimum_pct
    in_band = (
        rules.condonation.enabled
        and minimum is not None
        and eligibility is not None
        and minimum <= eligibility < threshold
    )
    possible_od = bucket.unapproved_od_periods if od.possible_unapproved else 0
    depends_on_od = (
        not passes
        and attended is not None
        and counted is not None
        and possible_od > 0
        and passes_threshold(attended, counted - possible_od, threshold, rules)
    )
    reason = None
    if raw is None:
        status = "unknown"
    else:
        status = "compliant" if passes else "below_minimum"
        if not passes and best_raw is not None and _comparison_pct(best_raw, rules) >= threshold:
            reason = "short in the worst case; ask the class in-charge for exact figures"
        elif passes and od_condition:
            reason = od_condition
        elif depends_on_od:
            reason = "reaching the normal threshold depends on OD exclusions"
        elif in_band:
            reason = "condonation is subject to the rule pack's conditions"
        elif passes and estimated:
            reason = "compliant in the estimated range; ask the class in-charge for exact figures"
    if reason:
        status = "conditional"
        warnings.append(f"{bucket_id}: {reason}.")

    attendance_description = "the worst-case estimate" if estimated else "attendance"
    if raw is not None and not passes:
        warnings.append(f"{bucket_id}: {attendance_description} is below the normal threshold.")
    if eligibility is not None and eligibility < buffer_threshold:
        warnings.append(
            f"{bucket_id}: {attendance_description} is below the safety-buffer threshold."
        )
    without_provisional = passes
    if od_condition and attended is not None and counted is not None:
        without_provisional = passes_threshold(
            attended, counted + bucket.excluded_od_periods, threshold, rules
        )
    od_confirmation_needed = bool(od_condition) or depends_on_od
    normal = _capacity(totals, threshold, weight, rules)
    buffered = _capacity(totals, buffer_threshold, weight, rules)
    short_by = None
    if not passes and normal.margin is not None and normal.margin < 0 and weight is not None:
        short_by = ceil(-Fraction(normal.margin) / weight)
    counts: dict[str, object] = {"A": attended, "T": counted}
    units = "weighted periods"
    ratio_formula = "100 * A / T, T > 0"
    rounding = rules.rounding
    traces = [
        source.trace(
            "A", attended, "Ledger attended total", units, "counting.mode", {"ledger_A": attended}
        ),
        source.trace(
            "T",
            counted,
            "Ledger counted total with approved OD excluded",
            units,
            "od.treatment",
            {
                "ledger_T": counted,
                "excluded_od_periods": bucket.excluded_od_periods,
            },
        ),
        source.trace("raw_pct", raw_pct, ratio_formula, "percent", "counting.mode", counts.copy()),
        source.trace(
            "eligibility_pct",
            eligibility_pct,
            f"Apply {rounding.eligibility} to {ratio_formula}",
            "percent",
            "rounding.eligibility",
            {**counts, "digits": rounding.digits},
        ),
        source.trace(
            "display_pct",
            display_pct,
            f"Apply half_up to {ratio_formula}",
            "percent",
            "rounding.display_digits",
            {**counts, "digits": display_digits},
        ),
        source.trace(
            "threshold_pct",
            threshold,
            "Configured normal minimum",
            "percent",
            threshold_path,
            {"configured_minimum_pct": threshold},
        ),
        source.trace(
            "buffer_threshold_pct",
            buffer_threshold,
            "min(100, threshold_pct + safety_buffer_pp)",
            "percent",
            threshold_path,
            {"threshold_pct": threshold, "safety_buffer_pp": buffer},
        ),
    ]
    if estimated and totals is not None and best_totals is not None:
        for metric, value, (case_a, case_t) in (
            ("worst_case_pct", worst_pct, totals),
            ("best_case_pct", best_pct, best_totals),
        ):
            traces.append(
                source.trace(
                    metric,
                    value,
                    f"Apply half_up to {ratio_formula} using the feasible estimate totals",
                    "percent",
                    "rounding.display_digits",
                    {
                        "A": case_a,
                        "T": case_t,
                        "digits": display_digits,
                        **(
                            {"unrecorded_classes": bucket.unknown_records}
                            if bucket.unknown_records
                            else {}
                        ),
                    },
                )
            )
    if weight is not None:
        traces.append(
            source.trace(
                "class_weight",
                weight,
                "Selected class weight",
                units,
                "counting.mode",
                {"class_label": label, "w": weight},
            )
        )
    capacity_inputs = {**counts, "w": weight, "class_label": label}
    for kind, default_weight in (
        ("theory", rules.counting.default_theory_periods),
        ("lab", rules.counting.default_lab_periods),
    ):
        class_weight = occurrence_weight(rules, default_weight)
        equivalent = (
            None
            if normal.margin is None
            else round_for_eligibility(Fraction(normal.margin) / class_weight, "half_up", 2)
        )
        traces.append(
            source.trace(
                f"margin_{kind}_classes",
                equivalent,
                "Round (A - (threshold_pct / 100) * T) / w to two decimal places",
                "class equivalents",
                threshold_path,
                {**counts, "threshold_pct": threshold, "w": class_weight},
            )
        )
    traces.extend(
        _capacity_traces(source, normal, threshold, threshold_path, capacity_inputs, rounding)
    )
    traces.extend(
        _capacity_traces(
            source,
            buffered,
            buffer_threshold,
            threshold_path,
            capacity_inputs,
            rounding,
            buffered=True,
        )
    )
    if short_by is not None:
        traces.append(
            source.trace(
                "short_by_classes",
                short_by,
                "Round the exact deficit divided by the class weight up to a whole class",
                "classes",
                threshold_path,
                {"margin_periods": normal.margin, "w": weight},
            )
        )
    provisional_counted = None
    if od_confirmation_needed:
        provisional_totals = totals
        if depends_on_od and attended is not None and counted is not None:
            provisional_totals = attended, counted - possible_od
        provisional_counted = provisional_totals[1] if provisional_totals else None
        provisional = _capacity(provisional_totals, threshold, weight, rules)
        traces.append(
            source.trace(
                "provisional_safe_skip_periods",
                provisional.periods,
                "Maximum additional counted absences if OD exclusions are confirmed",
                units,
                threshold_path,
                {"A": attended, "T": provisional_counted},
            )
        )
        for trace in traces:
            if (
                trace.metric
                in {
                    "safe_skip_periods",
                    "safe_skip_classes",
                    "buffer_safe_skip_periods",
                    "buffer_safe_skip_classes",
                }
                and trace.value is not None
            ):
                trace.value = 0
                trace.formula = "Allow zero additional absences until OD is confirmed"
    fee = rules.condonation.fee_inr if in_band else None
    if fee is not None:
        traces.append(
            source.trace(
                "conditional_fee_inr",
                fee,
                "Configured fee within the condonation band",
                "INR",
                "condonation.fee_inr",
                {
                    **counts,
                    "minimum_pct": minimum,
                    "threshold_pct": threshold,
                    "eligibility_pct": eligibility_pct,
                    "configured_fee_inr": fee,
                    "grounds": rules.condonation.grounds,
                    "requires_approval": rules.condonation.requires_approval,
                    "requires_certificate": rules.condonation.requires_certificate,
                },
            )
        )
    return BucketResult(
        bucket_id=bucket_id,
        A=attended,
        T=counted,
        raw_pct=raw_pct,
        eligibility_pct=eligibility_pct,
        display_pct=display_pct,
        worst_case_pct=worst_pct,
        best_case_pct=best_pct,
        unrecorded_only_count=unrecorded_only_count,
        threshold_pct=threshold,
        margin_periods=normal.margin,
        class_weight=weight,
        class_label=label,
        margin_classes=normal.class_margin,
        safe_skip_periods=0
        if od_confirmation_needed and normal.periods is not None
        else normal.periods,
        safe_skip_classes=0
        if od_confirmation_needed and normal.classes is not None
        else normal.classes,
        next_class_skip_count=None,
        counted_with_provisional_od=provisional_counted,
        od_confirmation_needed=od_confirmation_needed,
        threshold_met=passes if raw is not None else None,
        threshold_met_without_provisional_od=without_provisional if raw is not None else None,
        threshold_met_with_provisional_od=(passes or depends_on_od) if raw is not None else None,
        short_by_classes=short_by,
        buffer_threshold_pct=buffer_threshold,
        buffer_margin_periods=buffered.margin,
        buffer_margin_classes=buffered.class_margin,
        buffer_safe_skip_periods=(
            0 if od_confirmation_needed and buffered.periods is not None else buffered.periods
        ),
        buffer_safe_skip_classes=(
            0 if od_confirmation_needed and buffered.classes is not None else buffered.classes
        ),
        close_to_line=passes and eligibility < buffer_threshold,
        in_condonation_band=in_band,
        conditional_fee_inr=fee,
        quality=bucket.quality,
        status=status,
        status_reason=reason,
        traces=traces,
    )


def _prefix_count(
    buckets: Sequence[BucketResult],
    upcoming: Sequence[Occurrence],
    rules: RulePack,
    *,
    buffered: bool,
    provisional: bool = False,
) -> int | None:
    totals: dict[str, tuple[int, int, Decimal]] = {}
    for bucket in buckets:
        if bucket.od_confirmation_needed and not provisional:
            return 0
        threshold = bucket.buffer_threshold_pct if buffered else bucket.threshold_pct
        if bucket.A is not None and bucket.T and threshold is not None:
            counted = (
                bucket.counted_with_provisional_od
                if provisional and bucket.od_confirmation_needed
                else bucket.T
            )
            if counted is None:
                return None
            if not passes_threshold(bucket.A, counted, threshold, rules):
                return 0
            totals[bucket.bucket_id] = (bucket.A, counted, threshold)
    if not totals or len(totals) != len(buckets):
        return None
    for index, occurrence in enumerate(upcoming):
        key = buckets[0].bucket_id if rules.scope == "aggregate" else occurrence.subject_id
        a, t, threshold = totals[key]
        t += occurrence.weight
        if not passes_threshold(a, t, threshold, rules):
            return index
        totals[key] = (a, t, threshold)
    return len(upcoming)


def _prefix_traces(
    buckets: Sequence[BucketResult], upcoming: Sequence[Occurrence], rules: RulePack
) -> tuple[CalculationTrace, CalculationTrace]:
    source = _TraceSource(
        f"{rules.id} v{rules.version}, attendance ledger and upcoming schedule",
        (
            "Assumes you miss each class in order. These classes add only to the counted total.",
            "Uses the same conservative totals as the attendance results.",
        ),
    )
    traces = []
    for buffered in (False, True):
        trace = source.trace(
            "buffer_next_class_skip_count" if buffered else "next_class_skip_count",
            _prefix_count(buckets, upcoming, rules, buffered=buffered),
            (
                "Allow zero additional absences until OD is confirmed"
                if any(bucket.od_confirmation_needed for bucket in buckets)
                else "Count successive scheduled absences until the first threshold would fail"
            ),
            "classes",
            "rounding.eligibility and cutoff.inclusive",
            {
                "buckets": {
                    b.bucket_id: {
                        "A": b.A,
                        "T": b.T,
                        "threshold_pct": b.buffer_threshold_pct if buffered else b.threshold_pct,
                    }
                    for b in buckets
                },
                "rounding": rules.rounding.eligibility,
                "digits": rules.rounding.digits,
                "upcoming": ScheduledClassList(tuple(upcoming)),
            },
        )
        traces.append(trace)
    return traces[0], traces[1]


def _add_class_recovery(
    bucket: BucketResult, upcoming: Sequence[Occurrence], rules: RulePack
) -> None:
    if bucket.threshold_met is not False or bucket.A is None or bucket.T is None:
        return
    attended, counted = bucket.A, bucket.T
    weights: list[int] = []
    additional_periods = 0
    exact_deficit = -Fraction(bucket.margin_periods) if bucket.margin_periods is not None else 0
    for occurrence in upcoming:
        weights.append(occurrence.weight)
        additional_periods += occurrence.weight
        if (
            bucket.bucket_id == "aggregate"
            and bucket.short_by_classes is None
            and 0 < exact_deficit <= additional_periods
        ):
            bucket.short_by_classes = len(weights)
            bucket.traces.append(
                _TraceSource(
                    f"{rules.id} v{rules.version}, attendance ledger and upcoming schedule"
                ).trace(
                    "short_by_classes",
                    bucket.short_by_classes,
                    "Count the next class weights that cover the exact deficit",
                    "classes",
                    "counting.mode",
                    {"margin_periods": bucket.margin_periods, "class_weights": weights.copy()},
                )
            )
        attended += occurrence.weight
        counted += occurrence.weight
        if passes_threshold(attended, counted, bucket.threshold_pct, rules):
            bucket.recovery_class_count = len(weights)
            break
    bucket.traces.append(
        _TraceSource(
            f"{rules.id} v{rules.version}, attendance ledger and upcoming schedule",
            ("Attend every class in order, using each class's scheduled weight.",),
        ).trace(
            "recovery_class_count",
            bucket.recovery_class_count,
            "Count the next attended classes needed to reach the normal threshold",
            "classes",
            "rounding.eligibility and cutoff.inclusive",
            {
                "A": bucket.A,
                "T": bucket.T,
                "threshold_pct": bucket.threshold_pct,
                "class_weights": weights,
            },
        )
    )


def calculate_dashboard(
    ledger: LedgerResult,
    rule_pack: RulePack,
    *,
    subjects: Sequence[Subject] = (),
    safety_buffer_pp: Decimal | int = 2,
    class_weight: int | None = None,
    class_label: str | None = None,
    upcoming_occurrences: Sequence[Occurrence] | None = None,
    exam_cutoff_date: date | None = None,
    od_cap_teaching_days: int | None = None,
) -> DashboardResult:
    """Calculate current attendance and skip capacity from a dated ledger.

    Supply all timetable subjects for per-subject rules. Pass upcoming occurrences
    in schedule order from the expanded, cutoff-bounded schedule. An explicit cutoff
    can also bound the input here. A teaching-day OD cap, when supplied, must be the
    confirmed semester allowance in distinct teaching days.

    All skip capacity uses the rule's eligibility comparison. Scheduled capacity
    uses the actual sequence of class weights.
    """
    if isinstance(safety_buffer_pp, bool) or not isinstance(safety_buffer_pp, (Decimal, int)):
        raise ValueError("safety buffer must be a Decimal or integer")
    buffer = Decimal(safety_buffer_pp)
    if not buffer.is_finite() or not 0 <= buffer <= 100:
        raise ValueError("safety buffer must be between 0 and 100 percentage points")
    if class_weight is not None and (type(class_weight) is not int or class_weight <= 0):
        raise ValueError("class weight must be a positive integer")
    if od_cap_teaching_days is not None and (
        type(od_cap_teaching_days) is not int or od_cap_teaching_days < 0
    ):
        raise ValueError("the teaching-day OD cap must be a nonnegative integer")
    label = (class_label or "class") if class_weight is not None else None

    ledger_buckets = {bucket.subject_id: bucket for bucket in ledger.buckets}
    if len(ledger_buckets) != len(ledger.buckets):
        raise ValueError("duplicate ledger bucket IDs")
    if rule_pack.scope == "aggregate":
        if set(ledger_buckets) != {None}:
            raise ValueError("aggregate attendance requires one aggregate ledger bucket")
        enforced = [(None, ledger_buckets[None])]
    else:
        by_id = {subject.id: subject for subject in subjects}
        if len(by_id) != len(subjects) or not ledger_buckets.keys() <= by_id.keys():
            raise ValueError(
                "per-subject attendance requires distinct, known subjects for the ledger"
            )
        enforced = [
            (
                subject,
                ledger_buckets.get(subject.id)
                or LedgerBucket(subject.id, "unknown", None, 0, 0, 0, 0),
            )
            for subject in subjects
        ]

    od = _od_policy(ledger, rule_pack, od_cap_teaching_days)
    warnings = [*ledger.warnings, *od.warnings]
    buckets = []
    for subject, bucket in enforced:
        weight, class_kind = class_weight, label
        if subject is not None and weight is None:
            counting = rule_pack.counting
            default_weight = (
                counting.default_lab_periods
                if subject.kind == "lab"
                else counting.default_theory_periods
            )
            weight, class_kind = occurrence_weight(rule_pack, default_weight), subject.kind
        buckets.append(
            _calculate_bucket(bucket, rule_pack, subject, buffer, weight, class_kind, od, warnings)
        )
    statuses = {bucket.status for bucket in buckets}
    overall = next(
        (
            status
            for status in ("below_minimum", "unknown", "conditional", "compliant")
            if status in statuses
        ),
        "unknown",
    )
    traces: list[CalculationTrace] = []
    fees = [
        trace
        for bucket in buckets
        for trace in bucket.traces
        if trace.metric == "conditional_fee_inr"
    ]
    fee = rule_pack.condonation.fee_inr if fees and overall == "conditional" else None
    if fee is not None:
        traces.append(fees[0])
    next_skip = buffer_next_skip = None
    if upcoming_occurrences is not None:
        upcoming = [
            o
            for o in upcoming_occurrences
            if o.date > ledger.evaluated_at
            and (
                exam_cutoff_date is None
                or o.date < exam_cutoff_date
                or (rule_pack.cutoff.inclusive and o.date == exam_cutoff_date)
            )
        ]
        if len({o.occurrence_id for o in upcoming}) != len(upcoming) or any(
            o.weight <= 0 for o in upcoming
        ):
            raise ValueError("upcoming occurrences must have distinct IDs and positive weights")
        if rule_pack.scope == "per_subject" and {o.subject_id for o in upcoming} - by_id.keys():
            raise ValueError("upcoming occurrence references an unknown subject")
        for bucket in buckets:
            relevant = (
                upcoming
                if rule_pack.scope == "aggregate"
                else [o for o in upcoming if o.subject_id == bucket.bucket_id]
            )
            normal, buffered = _prefix_traces([bucket], relevant, rule_pack)
            bucket.next_class_skip_count = normal.value
            bucket.buffer_next_class_skip_count = buffered.value
            bucket.traces.extend([normal, buffered])
            if bucket.od_confirmation_needed:
                bucket.provisional_next_class_skip_count = _prefix_count(
                    [bucket], relevant, rule_pack, buffered=False, provisional=True
                )
                provisional_trace = normal.model_copy(deep=True)
                provisional_trace.metric = "provisional_next_class_skip_count"
                provisional_trace.formula = "Count successive missed classes if OD is confirmed"
                provisional_trace.value = bucket.provisional_next_class_skip_count
                provisional_trace.inputs["buckets"][bucket.bucket_id]["T"] = (
                    bucket.counted_with_provisional_od
                )
                bucket.traces.append(provisional_trace)
            _add_class_recovery(bucket, relevant, rule_pack)
        normal, buffered = _prefix_traces(buckets, upcoming, rule_pack)
        traces.extend([normal, buffered])
        next_skip, buffer_next_skip = normal.value, buffered.value
    return DashboardResult(
        evaluated_at=ledger.evaluated_at,
        buckets=buckets,
        overall_status=overall,
        warnings=warnings,
        conditional_fee_inr=fee,
        next_class_skip_count=next_skip,
        buffer_next_class_skip_count=buffer_next_skip,
        traces=traces,
    )
