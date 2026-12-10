"""Forecast leave and find recovery on the weighted teaching schedule."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date
from fractions import Fraction
from itertools import groupby
from math import ceil

from chhutti.engine.calculate import calculate_dashboard, passes_threshold
from chhutti.engine.ledger import LedgerResult
from chhutti.engine.models import (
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
from chhutti.engine.schedule import Occurrence

_FORECAST = "Assumes attendance at every scheduled class outside the inclusive leave dates."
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


def _project_ledger(
    ledger: LedgerResult,
    upcoming: Iterable[Occurrence],
    missed_ids: set[str],
    through: date,
    rules: RulePack,
) -> tuple[LedgerResult, dict[str | None, tuple[int, int]]]:
    additions: defaultdict[str | None, tuple[int, int]] = defaultdict(lambda: (0, 0))
    for item in upcoming:
        if item.date > through:
            break
        key = item.subject_id if rules.scope == "per_subject" else None
        a, t = additions[key]
        additions[key] = (
            a + (0 if item.occurrence_id in missed_ids else item.weight),
            t + item.weight,
        )
    buckets = tuple(
        replace(
            bucket,
            record_attended_periods=bucket.record_attended_periods
            + additions[bucket.subject_id][0],
            record_counted_periods=bucket.record_counted_periods + additions[bucket.subject_id][1],
        )
        for bucket in ledger.buckets
    )
    return replace(ledger, evaluated_at=through, buckets=buckets), additions


def _bucket_change(
    before: BucketResult, after: BucketResult, additions: tuple[int, int], rules: RulePack
) -> BucketChange:
    a, t = additions
    digits = rules.rounding.display_digits
    change = None
    if before.A is not None and before.T and after.A is not None and after.T:
        delta = 100 * (Fraction(after.A, after.T) - Fraction(before.A, before.T))
        change = round_for_eligibility(delta, "half_up", digits)
    assumptions = [_FORECAST]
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
                "Sum of all future weights",
                {"attended_weight": a, "missed_weight": t - a},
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
            trace.formula = "Baseline counted periods + all future weights"
            trace.inputs.update(baseline_T=before.T, counted_future_weight=t)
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
    formula = "max(0, ceil((p*T - A) / (1 - p))) for p < 1"
    if a is None or t is None:
        formula = "Additional periods are unknown without opening attendance totals."
    elif p < 1:
        periods = max(0, ceil((p * t - a) / (1 - p)))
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
            inputs={"A": a, "T": t, "threshold_pct": bucket.threshold_pct, "as_of": basis},
            source=f"{rules.id} v{rules.version}, attendance ledger and schedule",
            rule_path=next(
                trace.rule_path for trace in bucket.traces if trace.metric == "threshold_pct"
            ),
            assumptions=[
                "Period targets use the exact threshold. Recovery dates use eligibility rounding.",
                *([_WORST_CASE] if bucket.quality == "estimate" else []),
            ],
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
    walked = []
    status = "not before cutoff" if ends_at_cutoff else "not before horizon"
    reason = "The remaining schedule does not reach every normal threshold by the end date."
    if any(
        bucket.threshold_pct == 100
        and bucket.A is not None
        and bucket.T is not None
        and bucket.A < bucket.T
        for bucket in buckets
    ):
        status = "impossible"
        reason = "A 100% recovery target requires zero counted absences."
    elif not buckets or any(a is None or t is None for a, t in totals.values()):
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
                    walked.append((item.date, item.occurrence_id, key, item.weight))
                if all_pass():
                    passing_date = day
                    status = "found"
                    reason = "First scheduled date when every normal threshold is met."
                    break
            else:
                basis = through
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
                "attended_occurrences": walked,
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
    Attend-until confirms attendance before leave. All classes outside leave are
    attended through the selected horizon, which defaults to and is capped at
    the exam cutoff. All leave classes count as absences.
    """
    if leave_plan.start_date <= evaluation_date:
        raise ValueError("leave must start after the ledger evaluation date")
    last_counted = exam_cutoff_date.toordinal() - int(not rule_pack.cutoff.inclusive)
    if leave_plan.start_date.toordinal() > last_counted:
        raise ValueError("leave starts after the last counted day at the exam cutoff")
    for attend_until in (leave_plan.attend_until_date, attend_until_date):
        if attend_until is not None and attend_until >= leave_plan.start_date:
            raise ValueError("attend_until_date must be before start_date")
    horizon = min(leave_plan.horizon_date or exam_cutoff_date, exam_cutoff_date)
    upcoming = _upcoming(
        ledger, schedule, rule_pack, evaluation_date, exam_cutoff_date, horizon, subjects
    )
    missed = [
        item for item in upcoming if leave_plan.start_date <= item.date <= leave_plan.end_date
    ]
    missed_ids = {item.occurrence_id for item in missed}
    projected_ledger, additions = _project_ledger(ledger, upcoming, missed_ids, horizon, rule_pack)

    def dashboard(state: LedgerResult) -> DashboardResult:
        return calculate_dashboard(
            state,
            rule_pack,
            subjects=subjects,
            safety_buffer_pp=leave_plan.safety_buffer_pp,
            od_cap_teaching_days=od_cap_teaching_days,
        )

    baseline, projected = dashboard(ledger), dashboard(projected_ledger)
    changes = [
        _bucket_change(
            before,
            after,
            additions[None if rule_pack.scope == "aggregate" else after.bucket_id],
            rule_pack,
        )
        for before, after in zip(baseline.buckets, projected.buckets, strict=True)
    ]
    leave_end = min(leave_plan.end_date, horizon)
    post_leave = projected
    if leave_end < horizon:
        post_leave = dashboard(
            _project_ledger(ledger, upcoming, missed_ids, leave_end, rule_pack)[0]
        )
    recovery = _recover(
        post_leave,
        [item for item in upcoming if item.date > leave_end],
        rule_pack,
        horizon,
        ends_at_cutoff=horizon == exam_cutoff_date,
    )
    warnings = [_FORECAST]
    if any(bucket.quality == "estimate" for bucket in projected.buckets):
        warnings.append(_WORST_CASE)
    return SimulationResult(
        baseline=baseline,
        projected=projected,
        missed_occurrences=[
            MissedOccurrence(
                occurrence_id=item.occurrence_id,
                date=item.date,
                subject_id=item.subject_id,
                periods=item.weight,
            )
            for item in missed
        ],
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
            for item in missed
        ],
    )
