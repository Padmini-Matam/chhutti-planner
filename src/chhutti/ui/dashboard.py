"""Show current attendance and render traced results shared with the planner."""

from collections.abc import Iterable, Iterator, Mapping
from datetime import date
from decimal import Decimal
from typing import Literal

import streamlit as st

from chhutti.adapters.json_files import BackupState
from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import (
    AttendanceRecord,
    BucketResult,
    CalculationTrace,
    DashboardResult,
    RulePack,
)
from chhutti.engine.rules import unverified_items
from chhutti.engine.schedule import Occurrence, ScheduledClassList, expand_schedule
from chhutti.ui._session import DATE_FORMAT, save_state
from chhutti.ui.snapshot import class_in_charge_message

_INPUT_LABELS = {
    "A": "Attended total",
    "T": "Counted total",
    "ledger_A": "Attended total",
    "ledger_T": "Counted total",
    "baseline_A": "Attended before leave",
    "baseline_T": "Counted before leave",
    "w": "Weight of one class",
    "threshold_pct": "Normal threshold (%)",
    "configured_minimum_pct": "Normal threshold (%)",
    "digits": "Decimal places",
    "occurrence_id": "Scheduled class ID",
    "required_periods": "Additional attended periods",
    "upcoming": "Upcoming classes",
    "attended_occurrences": "Classes counted toward recovery",
}


def attendance_inputs(
    state: BackupState, evaluation_date: date
) -> tuple[LedgerResult, tuple[Occurrence, ...]]:
    """Prepare a dated ledger and the uncancelled, cutoff-bounded schedule."""
    schedule = expand_schedule(
        state.semester,
        state.timetable,
        state.rule_pack,
        state.semester.start_date,
        state.semester.exam_cutoff_date,
        cancelled_occurrence_ids={
            record.occurrence_id for record in state.records if record.status == "cancelled"
        },
    )
    ledger = build_ledger(
        state.snapshot,
        state.records,
        schedule,
        state.rule_pack,
        evaluation_date,
        subject_ids=(subject.id for subject in state.timetable.subjects),
    )
    return ledger, schedule


def bucket_names(state: BackupState) -> dict[str, str]:
    """Map enforced bucket IDs to their student-facing names."""
    if state.rule_pack.scope == "aggregate":
        return {"aggregate": "Overall attendance"}
    return {subject.id: subject.name for subject in state.timetable.subjects}


def number(value: Decimal | int | None) -> str:
    """Format an engine value without adding precision or trailing zeroes."""
    if value is None:
        return "Unknown"
    formatted = format(value, "f")
    return formatted.rstrip("0").rstrip(".") if "." in formatted else formatted


def _input_text(value: object) -> str:
    if isinstance(value, date):
        return value.strftime(DATE_FORMAT)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (tuple, list)):
        return ", ".join(_input_text(item) for item in value) or "None"
    if value is None or isinstance(value, (int, Decimal)):
        return number(value)
    return str(value)


def _input_rows(inputs: dict[object, object], prefix: str = "") -> Iterator[tuple[str, str]]:
    for key, value in inputs.items():
        if isinstance(value, ScheduledClassList):
            continue
        label = _INPUT_LABELS.get(key, str(key).replace("_", " ") if key else "Overall")
        label = prefix + label[0].upper() + label[1:] if label else prefix
        if isinstance(value, dict):
            yield from _input_rows(value, prefix=f"{label} · ")
        elif isinstance(value, list) and value and isinstance(value[0], tuple):
            yield label, " | ".join(_input_text(item) for item in value)
        else:
            yield label, _input_text(value)


def _percentage_line(trace: CalculationTrace, unit: str) -> str:
    attended, counted = trace.inputs["A"], trace.inputs["T"]
    return f"{attended} {unit} attended ÷ {counted} {unit} counted × 100 = {number(trace.value)}%"


def _rule_text(bucket: BucketResult, rules: RulePack) -> str:
    rounding = rules.rounding
    rounding_text = {
        "exact": "compares the exact percentage",
        "half_up": f"rounds to {rounding.digits} decimal places, with halves rounded up",
        "floor": f"rounds down to {rounding.digits} decimal places",
        "ceil": f"rounds up to {rounding.digits} decimal places",
    }
    scope = "This subject" if rules.scope == "per_subject" else "Overall attendance"
    return (
        f"{scope} must reach {number(bucket.threshold_pct)}%. "
        f"For this comparison, the rule pack {rounding_text[rounding.eligibility]}."
    )


def show_math(
    what: str,
    traces: Iterable[CalculationTrace],
    *,
    subjects: Mapping[str, str],
    bucket: BucketResult | None = None,
    rules: RulePack | None = None,
) -> None:
    """Show human-readable calculations, assumptions and named input rows."""
    items = list(traces)
    with st.expander(f"Show the math for {what}"):
        if bucket is not None and rules is not None:
            unit = "classes" if rules.counting.mode == "sessions" else "periods"
            if bucket.display_pct is None:
                st.write("A percentage needs known attendance and at least one counted class.")
            elif bucket.quality == "estimate":
                for label, metric in (
                    ("Worst case", "worst_case_pct"),
                    ("Best case", "best_case_pct"),
                ):
                    trace = next((item for item in items if item.metric == metric), None)
                    if trace is not None and trace.value is not None:
                        st.write(f"{label} · {_percentage_line(trace, unit)}")
            else:
                trace = next(item for item in items if item.metric == "display_pct")
                st.write(_percentage_line(trace, unit))
            st.write(_rule_text(bucket, rules))
            if bucket.close_to_line:
                st.write(f"Safety buffer target · {number(bucket.buffer_threshold_pct)}%")
        elif items:
            st.write(items[0].formula)

        assumptions = dict.fromkeys(assumption for item in items for assumption in item.assumptions)
        if assumptions:
            st.write("**Assumptions**")
            for assumption in assumptions:
                st.write(f"- {assumption}")
        if bucket is not None and rules is not None and bucket.margin_periods is not None:
            st.write(
                f"Exact margin · {number(bucket.margin_periods)} {unit}. "
                "Subtract the threshold share of the counted total from the attended total."
            )
        case_labels = {"worst_case_pct": "Worst case · ", "best_case_pct": "Best case · "}
        rows = dict.fromkeys(
            row
            for item in items
            for row in _input_rows(item.inputs, case_labels.get(item.metric, ""))
        )
        if bucket is None:
            for item in items:
                if item.value is not None:
                    rows.update(dict.fromkeys(_input_rows({item.metric: item.value})))
        if rows:
            st.table(
                [{"Input": label, "Value": value} for label, value in rows],
                hide_index=True,
                alt=f"Calculation inputs for {what}",
            )
        class_lists = dict.fromkeys(
            (key, value)
            for item in items
            for key, value in item.inputs.items()
            if isinstance(value, ScheduledClassList)
        )
        for key, classes in class_lists:
            count = classes.class_count
            periods = classes.period_count
            unit = "period" if periods == 1 else "periods"
            label = f"{_INPUT_LABELS[key]} · {count} {_class_word(count)}, {periods} {unit}"
            if not classes.occurrences:
                st.write(label)
                continue
            with st.expander(label):
                for occurrence in classes.occurrences:
                    subject = subjects[occurrence.subject_id]
                    periods = occurrence.scheduled_periods
                    unit = "period" if periods == 1 else "periods"
                    st.write(f"{occurrence.date:{DATE_FORMAT}} · {subject} · {periods} {unit}")
        if items:
            st.write(f"Rule and data source · {items[0].source}")


def _condonation(bucket: BucketResult, rules: RulePack) -> str:
    policy = rules.condonation
    medical = "medical" in policy.grounds
    fee = bucket.conditional_fee_inr
    needs = []
    if policy.requires_certificate:
        needs.append("certificate")
    if policy.requires_approval:
        needs.append("approval")
    if fee is not None:
        needs.append(f"₹{fee}")
    grounds = "Medical condonation" if medical else "Condonation"
    details = (
        " and ".join(needs) if len(needs) <= 2 else ", ".join(needs[:-1]) + f" and {needs[-1]}"
    )
    return f"{grounds} may be possible" + (f": needs {details}." if details else ".")


def attendance_text(bucket: BucketResult) -> str:
    """Label exact results and distinguish both ends of an estimate."""
    if bucket.quality == "estimate":
        if bucket.worst_case_pct is not None and bucket.best_case_pct is not None:
            return (
                f"Attendance estimate · {number(bucket.worst_case_pct)}% (worst case) "
                f"to {number(bucket.best_case_pct)}% (best case)"
            )
        return "Attendance estimate · worst case unknown"
    if bucket.display_pct is None:
        return "Attendance · Unknown"
    return f"Attendance · {number(bucket.display_pct)}%"


def _too_low(bucket: BucketResult, subject: str | None) -> str:
    threshold = number(bucket.threshold_pct)
    if bucket.quality != "estimate":
        if subject:
            return f"{subject} is at {number(bucket.display_pct)}%, below {threshold}%."
        return f"Below the normal {threshold}%."

    prefix = f"For {subject}, in" if subject else "In"
    count = bucket.unrecorded_only_count
    worst = number(bucket.worst_case_pct)
    if count is not None and bucket.best_case_pct is not None:
        classes = (
            f"all {count} unrecorded {_class_word(count)}" if count > 1 else "the unrecorded class"
        )
        return (
            f"{prefix} the worst case (if you missed {classes}), "
            f"you'd be at {worst}%, below {threshold}%. "
            f"If you attended {'them' if count > 1 else 'it'}, {number(bucket.best_case_pct)}%."
        )
    message = f"{prefix} the worst case, you'd be at {worst}%, below {threshold}%."
    if bucket.best_case_pct is not None:
        message += f" The best-case estimate is {number(bucket.best_case_pct)}%."
    return message


def _class_word(count: int) -> str:
    return "class" if count == 1 else "classes"


def _recovery_action(bucket: BucketResult, subject: str | None) -> str:
    name = f" {subject}" if subject else ""
    count = bucket.recovery_class_count
    if count is None:
        action = "The remaining timetable has too few classes to reach the threshold."
    else:
        action = f"Attend your next {count}{name} {_class_word(count)} to recover."
    short = bucket.short_by_classes
    if short is not None and count is not None:
        action = (
            f"Short by about {short} {_class_word(short)}; "
            f"attend your next {count}{name} {_class_word(count)} to recover."
        )
    return action


def _action(bucket: BucketResult, subject: str | None, skip_count: int | None) -> str:
    if bucket.od_confirmation_needed:
        return "Safe skips · 0 until your OD is confirmed."
    if bucket.threshold_met is False:
        return _recovery_action(bucket, subject)
    if skip_count == 0:
        return "You can't miss any class right now."
    if skip_count is not None:
        return f"You can miss your next {skip_count} scheduled {_class_word(skip_count)}."
    return "Confirm your attendance totals before planning any absences."


def render_bucket(
    bucket: BucketResult,
    rules: RulePack,
    what: str,
    *,
    subjects: Mapping[str, str],
    subject: str | None = None,
    show_failure: bool = True,
    show_condonation: bool = True,
    show_action: bool = True,
    cutoff: bool = False,
    heading: str | None = None,
) -> None:
    """Display a bucket's result and the traces behind its numbers."""
    if heading is not None:
        st.write(f"**{heading}**")
    attendance = attendance_text(bucket)
    if subject and bucket.threshold_met is False and not show_failure:
        st.error(attendance)
    else:
        st.write(attendance)
    st.write(f"Normal threshold · {number(bucket.threshold_pct)}%")
    if bucket.threshold_met is False:
        failure = _too_low(bucket, subject) if show_failure else ""
        if bucket.in_condonation_band and show_condonation:
            st.warning(f"{failure} {_condonation(bucket, rules)}".strip())
        elif failure:
            st.error(failure)
    if bucket.threshold_met and bucket.status != "compliant" and bucket.status_reason:
        st.write(bucket.status_reason.capitalize() + ".")
    if show_action and not cutoff:
        st.write(_action(bucket, subject, bucket.next_class_skip_count))
    provisional = bucket.provisional_next_class_skip_count
    if bucket.od_confirmation_needed and provisional is not None and not cutoff:
        st.write(
            f"If OD is confirmed, the provisional allowance is {provisional} "
            f"scheduled {_class_word(provisional)}."
        )
    displayed = {
        "A",
        "T",
        "display_pct",
        "worst_case_pct",
        "best_case_pct",
        "threshold_pct",
        "buffer_threshold_pct",
        "margin_periods",
        "short_by_classes",
        "recovery_class_count",
        "next_class_skip_count",
        "provisional_next_class_skip_count",
        "provisional_safe_skip_periods",
    }
    traces = [trace for trace in bucket.traces if trace.metric in displayed]
    show_math(what, traces, subjects=subjects, bucket=bucket, rules=rules)


def render_rule_note(rules: RulePack) -> None:
    """Keep policy uncertainties visible even when a calculation is unavailable."""
    items = unverified_items(rules)
    if items:
        unit = "rule" if len(items) == 1 else "rules"
        st.warning(f"⚠ Provisional: {len(items)} {unit} not yet confirmed (see details)")
        with st.expander("Rule details"):
            for item in items:
                st.write(f"- {item}")


def _save_recent_classes(
    state: BackupState, classes: Iterable[Occurrence], status: Literal["present", "absent"]
) -> None:
    records = {record.occurrence_id: record for record in state.records}
    for item in classes:
        records[item.occurrence_id] = AttendanceRecord(
            occurrence_id=item.occurrence_id,
            date=item.date,
            subject_id=item.subject_id,
            status=status,
        )
    save_state(state.model_copy(update={"records": list(records.values())}), "Attendance updated.")


def render_recent_classes(state: BackupState, ledger: LedgerResult) -> None:
    """Resolve unrecorded classes using ordinary session attendance records."""
    classes = ledger.unresolved_occurrences
    if not classes:
        return
    subjects = {subject.id: subject.name for subject in state.timetable.subjects}
    times = {
        session.id: session.start_time
        for session in [*state.timetable.slots, *state.timetable.extra_sessions]
    }
    st.subheader(f"Since your last update ({state.snapshot.as_of:%d/%m})")
    st.write("Until you update these classes, the worst case counts them as missed.")
    if st.button("I attended all of these", type="primary"):
        _save_recent_classes(state, classes, "present")
    for item in classes:
        starts = times[item.occurrence_id.rpartition("@")[0]]
        label = f"{item.date:{DATE_FORMAT}} at {starts:%H:%M} · {subjects[item.subject_id]}"
        with st.container(horizontal=True, vertical_alignment="center"):
            st.write(label)
            if st.button(
                "I missed this",
                key=f"missed_{state.semester.id}_{item.occurrence_id}",
                help=f"Record this class as missed. {label}",
            ):
                _save_recent_classes(state, (item,), "absent")


def render_dashboard(state: BackupState, result: DashboardResult, ledger: LedgerResult) -> None:
    """Render the verdict and action above the dated attendance details."""
    rules = state.rule_pack
    names = bucket_names(state)
    subjects = {subject.id: subject.name for subject in state.timetable.subjects}
    failing = [bucket for bucket in result.buckets if bucket.threshold_met is False]
    ordered = sorted(result.buckets, key=lambda bucket: bucket.threshold_met is not False)
    focus = next((bucket for bucket in ordered if bucket.od_confirmation_needed), ordered[0])
    if failing:
        focus = failing[0]
    st.header("Dashboard")
    status, rule_note = st.columns([3, 2])
    with status:
        if failing and rules.scope == "per_subject":
            for bucket in failing:
                st.error(
                    _too_low(bucket, names[bucket.bucket_id]) + " Passing overall doesn't fix this."
                )
        elif not failing and result.overall_status == "compliant":
            if any(bucket.close_to_line for bucket in result.buckets):
                st.warning("Meets the threshold, with little room for absences")
            else:
                st.success("Meets the attendance threshold")
        elif not failing:
            st.info("Attendance needs confirmation")
        st.write(f"{state.semester.label} · As of {result.evaluated_at:{DATE_FORMAT}}")
        if rules.scope == "aggregate":
            render_bucket(focus, rules, "current overall attendance", subjects=subjects)
        else:
            if not failing:
                for bucket in ordered:
                    st.write(
                        f"{names[bucket.bucket_id]} · {attendance_text(bucket)} "
                        f"(minimum {number(bucket.threshold_pct)}%)"
                    )
            st.write(_action(focus, names[focus.bucket_id], result.next_class_skip_count))
            if result.next_class_skip_count not in (None, 0) and not focus.od_confirmation_needed:
                show_math("overall safe skips", result.traces, subjects=subjects)
    with rule_note:
        render_rule_note(rules)

    for warning in result.warnings:
        if not any(warning.startswith(f"{bucket.bucket_id}: ") for bucket in result.buckets):
            st.warning(warning)
    render_recent_classes(state, ledger)
    if state.snapshot.quality != "exact" or any(bucket.A is None for bucket in result.buckets):
        st.write("**Message for your class in-charge**")
        st.write(class_in_charge_message(rules, result.evaluated_at))
    if rules.scope == "per_subject":
        condonation_bucket = next(
            (bucket for bucket in ordered if bucket.in_condonation_band), None
        )
        for bucket in ordered:
            name = names[bucket.bucket_id]
            st.subheader(name)
            render_bucket(
                bucket,
                rules,
                name,
                subjects=subjects,
                subject=name,
                show_failure=False,
                show_condonation=bucket is condonation_bucket,
                show_action=bucket is not focus,
            )
