"""Forecast leave and find recovery on the weighted teaching schedule."""

from collections.abc import Iterable, Sequence
from datetime import date
from fractions import Fraction
from itertools import groupby
from math import ceil

from chhutti.engine.calculate import calculate_dashboard, passes_threshold
from chhutti.engine.ledger import LedgerResult, apply_attendance_records, od_day_cap
from chhutti.engine.models import (
    AttendanceRecord,
    BucketChange,
    BucketResult,
    CalculationTrace,
    DashboardResult,
    LeavePlan,
    MissedOccurrence,
    RecoveryRequirement,
    RecoveryResult,
    RulePack,
    SimulationResult,
    Subject,
)
from chhutti.engine.rules import round_for_eligibility
from chhutti.engine.schedule import Occurrence, ScheduledClassList

_FORECAST = "Assumes attendance at scheduled classes unless marked as missed in the forecast."
_PRE_LEAVE = "Classes after attend-until and before the start of leave are counted as missed."
_OD_OVER_CAP = "Planned OD dates beyond the confirmed semester cap are counted as missed."
_OD_CONDITIONAL = "Approved OD exclusions are provisional until the OD cap basis is confirmed."
_WORST_CASE = "Uses the worst-case feasible attendance estimate."


def _upcoming(
    ledger: LedgerResult,
    schedule: Iterable[Occurrence],
    rule_pack: RulePack,
    evaluation_date: date,
    exam_cutoff_date: date,
    horizon: date,
    subjects: Sequence[Subject],
) -> list[Occurrence]:
    if ledger.evaluated_at != evaluation_date:
        raise ValueError("evaluation date must match the current ledger")
    last_counted = exam_cutoff_date.toordinal() - int(not rule_pack.cutoff.inclusive)
    upcoming = sorted(
        (
            item
            for item in schedule
            if evaluation_date < item.date <= horizon and item.date.toordinal() <= last_counted
        ),
        key=lambda item: item.date,
    )
    if len({item.occurrence_id for item in upcoming}) != len(upcoming) or any(
        type(item.weight) is not int or item.weight <= 0 for item in upcoming
    ):
        raise ValueError("upcoming occurrences must have distinct IDs and positive integer weights")
    if rule_pack.scope == "per_subject" and {item.subject_id for item in upcoming} - {
        subject.id for subject in subjects
    }:
        raise ValueError("upcoming occurrence references an unknown subject")
    return upcoming


def _forecast_records(
    ledger: LedgerResult,
    upcoming: Sequence[Occurrence],
    leave_ids: set[str],
    pre_leave_ids: set[str],
    plan: LeavePlan,
    rules: RulePack,
    teaching_day_cap: int | None,
) -> tuple[list[tuple[Occurrence, AttendanceRecord]], bool]:
    cap = od_day_cap(rules.od, teaching_day_cap) if rules.od.cap_basis_confirmed else None
    approved_dates = set(ledger.approved_od_dates)
    opening_days = ledger.opening_od_days_used or 0
    records = []
    over_cap = False
    for item in upcoming:
        on_leave = item.occurrence_id in leave_ids
        status = "absent" if on_leave or item.occurrence_id in pre_leave_ids else "present"
        if on_leave and plan.leave_type == "medical":
            status = "medical"
        if on_leave and plan.leave_type == "od":
            status = "od"
            if (
                cap is not None
                and plan.approved
                and rules.od.enabled
                and item.date not in approved_dates
            ):
                if opening_days + len(approved_dates) >= cap:
                    status = "absent"
                    over_cap = True
                else:
                    approved_dates.add(item.date)
        records.append(
            (
                item,
                AttendanceRecord(
                    occurrence_id=item.occurrence_id,
                    date=item.date,
                    subject_id=item.subject_id,
                    status=status,
                    approved=status in ("medical", "od") and plan.approved,
                ),
            )
        )
    return records, over_cap


def _bucket_change(
    before: BucketResult,
    after: BucketResult,
    additions: tuple[int, int, int],
    rules: RulePack,
    forecast_assumptions: Sequence[str],
) -> BucketChange:
    a, t, excluded_od = additions
    digits = rules.rounding.display_digits
    change = None
    if before.A is not None and before.T and after.A is not None and after.T:
        delta = 100 * (Fraction(after.A, after.T) - Fraction(before.A, before.T))
        change = round_for_eligibility(delta, "half_up", digits)
    assumptions = list(forecast_assumptions)
    if after.quality == "estimate":
        assumptions.append(_WORST_CASE)
    traces = [
        CalculationTrace(
            metric=metric,
            value=value,
            formula=formula,
            inputs=inputs,
            units=units,
            rule_path=path,
            source="Attendance ledger and scheduled leave forecast",
            assumptions=assumptions,
        )
        for metric, value, formula, inputs, units, path in (
            (
                "attended_periods",
                a,
                "Sum of attended future weights",
                {"attended_weight": a},
                "weighted periods",
                "counting.mode",
            ),
            (
                "counted_periods",
                t,
                "Sum of attended and counted missed future weights",
                {
                    "attended_weight": a,
                    "counted_missed_weight": t - a,
                    "excluded_od_weight": excluded_od,
                },
                "weighted periods",
                "counting.mode",
            ),
            (
                "percentage_points",
                change,
                "Display-round 100 * (projected A/T - baseline A/T)",
                {
                    "baseline_A": before.A,
                    "baseline_T": before.T,
                    "projected_A": after.A,
                    "projected_T": after.T,
                    "digits": digits,
                },
                "percentage points",
                "rounding.display_digits",
            ),
        )
    ]
    for trace in after.traces:
        trace.assumptions.extend(assumptions)
        if trace.metric == "A":
            trace.formula = "Baseline attended periods + attended future weights"
            trace.inputs.update(baseline_A=before.A, attended_future_weight=a)
        elif trace.metric == "T":
            trace.formula = "Baseline counted periods + counted future weights"
            trace.inputs.update(
                baseline_T=before.T, counted_future_weight=t, excluded_future_od_weight=excluded_od
            )
    return BucketChange(
        bucket_id=after.bucket_id,
        attended_periods=a,
        counted_periods=t,
        percentage_points=change,
        traces=traces,
    )


def _requirement(
    bucket: BucketResult, totals: tuple[int | None, int | None], rules: RulePack, basis: date
) -> RecoveryRequirement:
    a, t = totals
    p = Fraction(bucket.threshold_pct) / 100
    periods = None
    formula = "max(0, ceil((p*T - A) / (1 - p))) for a nonempty history and p < 1"
    assumptions = ["Period targets below 100% use the exact threshold."]
    inputs = {"A": a, "T": t, "threshold_pct": bucket.threshold_pct, "as_of": basis}
    if a is None or t is None:
        formula = "Additional periods are unknown without opening attendance totals."
    elif t == 0:
        periods = 1
        formula = "One attended period makes the first counted ratio 1/1."
    elif p < 1:
        periods = max(0, ceil((p * t - a) / (1 - p)))
    elif rules.rounding.eligibility in ("half_up", "ceil"):
        scale = 100 * 10**rules.rounding.digits
        if rules.rounding.eligibility == "half_up":
            scale *= 2
            periods = max(0, scale * (t - a) - t)
            formula = "max(0, 2 * 100 * 10^digits * (T - A) - T) for half-up rounding to 100%"
        else:
            periods = max(0, scale * (t - a) - t + 1)
            formula = "max(0, 100 * 10^digits * (T - A) - T + 1) for ceiling rounding to 100%"
        inputs["digits"] = rules.rounding.digits
    elif a < t:
        formula = "No finite number of attended periods can make A = T after an absence."
    else:
        periods = 0
        formula = "Zero additional periods to cover a deficit when A = T."
    return RecoveryRequirement(
        bucket_id=bucket.bucket_id,
        required_periods=periods,
        trace=CalculationTrace(
            metric="required_periods",
            value=periods,
            formula=formula,
            units="weighted periods",
            inputs=inputs,
            source=f"{rules.id} v{rules.version}, attendance ledger and schedule",
            rule_path=next(
                trace.rule_path for trace in bucket.traces if trace.metric == "threshold_pct"
            ),
            assumptions=[*assumptions, *([_WORST_CASE] if bucket.quality == "estimate" else [])],
        ),
    )


def _recover(
    start: DashboardResult,
    upcoming: Sequence[Occurrence],
    rules: RulePack,
    through: date,
    *,
    ends_at_cutoff: bool,
) -> RecoveryResult:
    buckets = start.buckets
    initial = {bucket.bucket_id: (bucket.A, bucket.T) for bucket in buckets}
    totals = initial.copy()
    thresholds = {bucket.bucket_id: bucket.threshold_pct for bucket in buckets}

    def all_pass() -> bool:
        return all(
            a is not None and t is not None and passes_threshold(a, t, thresholds[key], rules)
            for key, (a, t) in totals.items()
        )

    assumptions = ["Attends every scheduled occurrence after the starting date."]
    if any(bucket.quality == "estimate" for bucket in buckets):
        assumptions.append(_WORST_CASE)
    passing_date = None
    basis = start.evaluated_at
    walked: list[Occurrence] = []
    status = "not before cutoff" if ends_at_cutoff else "not before horizon"
    reason = "The remaining schedule does not reach every normal threshold by the end date."
    if not buckets or any(a is None or t is None for a, t in totals.values()):
        status = "unknown"
        reason = "Opening attendance is missing for an enforced bucket."
    elif start.evaluated_at <= through:
        if all_pass():
            status = "already passing"
            reason = "Every normal threshold is met on the starting date."
        else:
            for day, occurrences in groupby(upcoming, key=lambda item: item.date):
                for item in occurrences:
                    key = buckets[0].bucket_id if rules.scope == "aggregate" else item.subject_id
                    a, t = totals[key]
                    assert a is not None and t is not None
                    totals[key] = (a + item.weight, t + item.weight)
                    walked.append(item)
                if all_pass():
                    passing_date = day
                    status = "found"
                    reason = "First scheduled date when every normal threshold is met."
                    break
            else:
                basis = through
                if any(
                    thresholds[key] == 100
                    and a is not None
                    and t is not None
                    and a < t
                    and not passes_threshold(a, t, thresholds[key], rules)
                    for key, (a, t) in totals.items()
                ):
                    status = "impossible"
                    reason = (
                        "Even attending every remaining class cannot meet the 100% threshold "
                        "under the eligibility rounding rule by the end date."
                    )
    if _WORST_CASE in assumptions:
        reason += f" {_WORST_CASE}"
    requirements_totals = initial if basis == start.evaluated_at else totals
    return RecoveryResult(
        date=passing_date,
        status=status,
        reason=reason,
        requirements_as_of=basis,
        requirements=[
            _requirement(bucket, requirements_totals[bucket.bucket_id], rules, basis)
            for bucket in buckets
        ],
        trace=CalculationTrace(
            metric="recovery_date",
            value=None,
            formula="First date all enforced buckets pass after attending scheduled classes",
            inputs={
                "start_date": start.evaluated_at,
                "through": through,
                "passing_date": passing_date,
                "status": status,
                "initial_totals": initial,
                "ending_totals": totals,
                "thresholds_pct": thresholds,
                "rounding": rules.rounding.eligibility,
                "digits": rules.rounding.digits,
                "attended_occurrences": ScheduledClassList(tuple(walked)),
            },
            units="date",
            source=f"{rules.id} v{rules.version}, attendance ledger and schedule",
            rule_path="rounding.eligibility and cutoff.inclusive",
            assumptions=assumptions,
        ),
    )


def recovery_date(
    ledger: LedgerResult,
    schedule: Iterable[Occurrence],
    rule_pack: RulePack,
    evaluation_date: date,
    exam_cutoff_date: date,
    *,
    subjects: Sequence[Subject] = (),
) -> RecoveryResult:
    """Find recovery from the dated ledger, attending every future class through cutoff.

    The ledger may represent current or post-leave totals. Period targets are measured
    at the start if recovery is found, and at cutoff if the schedule ends short.
    Supply all timetable subjects when using per-subject rules.
    """
    upcoming = _upcoming(
        ledger, schedule, rule_pack, evaluation_date, exam_cutoff_date, exam_cutoff_date, subjects
    )
    start = calculate_dashboard(ledger, rule_pack, subjects=subjects)
    return _recover(start, upcoming, rule_pack, exam_cutoff_date, ends_at_cutoff=True)


def _missed_occurrences(items: Sequence[Occurrence]) -> list[MissedOccurrence]:
    return [
        MissedOccurrence(
            occurrence_id=item.occurrence_id,
            date=item.date,
            subject_id=item.subject_id,
            periods=item.weight,
        )
        for item in items
    ]


def simulate_leave(
    ledger: LedgerResult,
    schedule: Iterable[Occurrence],
    rule_pack: RulePack,
    leave_plan: LeavePlan,
    evaluation_date: date,
    exam_cutoff_date: date,
    *,
    attend_until_date: date | None = None,
    subjects: Sequence[Subject] = (),
    od_cap_teaching_days: int | None = None,
) -> SimulationResult:
    """Compare today's ledger to a leave forecast and check recovery after leave.

    A ledger covers its evaluation date, so only later dates can be forecast.
    Classes after attend-until and before leave are counted as missed. The keyword
    argument takes precedence over the plan's attend-until date. Attendance resumes
    after leave through the horizon. Approved OD can reduce counted periods.
    """
    if leave_plan.start_date <= evaluation_date:
        raise ValueError("leave must start after the ledger evaluation date")
    last_counted = exam_cutoff_date.toordinal() - int(not rule_pack.cutoff.inclusive)
    if leave_plan.start_date.toordinal() > last_counted:
        raise ValueError("leave starts after the last counted day at the exam cutoff")
    for attend_until in (leave_plan.attend_until_date, attend_until_date):
        if attend_until is not None and attend_until >= leave_plan.start_date:
            raise ValueError("attend_until_date must be before start_date")
    attend_until = attend_until_date or leave_plan.attend_until_date
    horizon = min(leave_plan.horizon_date or exam_cutoff_date, exam_cutoff_date)
    if horizon < min(leave_plan.end_date, exam_cutoff_date):
        raise ValueError("forecast horizon must cover leave through the exam cutoff")
    upcoming = _upcoming(
        ledger, schedule, rule_pack, evaluation_date, exam_cutoff_date, horizon, subjects
    )

    def dashboard(state: LedgerResult) -> DashboardResult:
        return calculate_dashboard(
            state,
            rule_pack,
            subjects=subjects,
            safety_buffer_pp=leave_plan.safety_buffer_pp,
            upcoming_occurrences=upcoming,
            exam_cutoff_date=exam_cutoff_date,
            od_cap_teaching_days=od_cap_teaching_days,
        )

    baseline = dashboard(ledger)
    missed = [
        item for item in upcoming if leave_plan.start_date <= item.date <= leave_plan.end_date
    ]
    pre_leave_missed = [
        item
        for item in upcoming
        if attend_until is not None and attend_until < item.date < leave_plan.start_date
    ]
    records, over_cap = _forecast_records(
        ledger,
        upcoming,
        {item.occurrence_id for item in missed},
        {item.occurrence_id for item in pre_leave_missed},
        leave_plan,
        rule_pack,
        od_cap_teaching_days,
    )
    projected_ledger = apply_attendance_records(ledger, records, rule_pack, horizon)
    warnings = [_FORECAST]
    if pre_leave_missed:
        warnings.append(_PRE_LEAVE)
    if over_cap:
        warnings.append(_OD_OVER_CAP)
    conditional_od = (
        not rule_pack.od.cap_basis_confirmed
        and projected_ledger.approved_od_dates != ledger.approved_od_dates
    )
    if conditional_od:
        warnings.append(_OD_CONDITIONAL)

    projected = dashboard(projected_ledger)
    opening = {bucket.subject_id: bucket for bucket in ledger.buckets}
    additions = {}
    for bucket in projected_ledger.buckets:
        prior = opening.get(bucket.subject_id)
        additions[bucket.subject_id] = (
            bucket.record_attended_periods - (prior.record_attended_periods if prior else 0),
            bucket.record_counted_periods - (prior.record_counted_periods if prior else 0),
            bucket.record_od_periods - (prior.record_od_periods if prior else 0),
        )
    changes = [
        _bucket_change(
            before,
            after,
            additions.get(None if rule_pack.scope == "aggregate" else after.bucket_id, (0, 0, 0)),
            rule_pack,
            warnings,
        )
        for before, after in zip(baseline.buckets, projected.buckets, strict=True)
    ]
    leave_end = min(leave_plan.end_date, horizon)
    post_leave = projected.model_copy(deep=True)
    if leave_end < horizon:
        post_leave = dashboard(apply_attendance_records(ledger, records, rule_pack, leave_end))
        for bucket in post_leave.buckets:
            for trace in bucket.traces:
                trace.assumptions.extend(warnings)
    warnings.extend(warning for warning in projected.warnings if warning not in baseline.warnings)
    recovery = _recover(
        post_leave,
        [item for item in upcoming if item.date > leave_end],
        rule_pack,
        horizon,
        ends_at_cutoff=horizon == exam_cutoff_date,
    )
    if conditional_od:
        recovery.reason += f" {_OD_CONDITIONAL}"
        recovery.trace.assumptions.append(_OD_CONDITIONAL)
    if any(bucket.quality == "estimate" for bucket in projected.buckets):
        warnings.append(_WORST_CASE)
    return SimulationResult(
        baseline=baseline,
        projected=projected,
        post_leave=post_leave,
        missed_occurrences=_missed_occurrences(missed),
        pre_leave_missed_occurrences=_missed_occurrences(pre_leave_missed),
        bucket_changes=changes,
        recovery_date=recovery.date,
        recovery_reason=recovery.reason,
        recovery=recovery,
        warnings=warnings,
        traces=[
            CalculationTrace(
                metric="missed_occurrence_weight",
                value=item.weight,
                formula="Weight assigned to the scheduled occurrence by the counting rule",
                inputs={
                    "occurrence_id": item.occurrence_id,
                    "date": item.date,
                    "subject_id": item.subject_id,
                    "counting_mode": rule_pack.counting.mode,
                },
                units="weighted periods",
                rule_path="counting.mode",
                source=f"{rule_pack.id} v{rule_pack.version} and schedule",
            )
            for item in [*pre_leave_missed, *missed]
        ],
    )
