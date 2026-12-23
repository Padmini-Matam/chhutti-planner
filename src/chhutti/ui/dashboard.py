"""Show current attendance and render traced results shared with the planner."""

from collections.abc import Iterable, Iterator, Mapping
from datetime import date
from decimal import Decimal
from typing import Any, Literal

import streamlit as st

from chhutti.adapters.json_files import BackupState
from chhutti.engine.calculate import eligibility_trace_percentage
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
from chhutti.engine.simulate import recovery_date
from chhutti.ui._session import DATE_FORMAT, save_state
from chhutti.ui.components import metric_tile, plain_markdown, status_card, subject_card
from chhutti.ui.snapshot import class_in_charge_message

_INPUT_LABELS = {
    "A": "Attended total (A)",
    "T": "Counted total (T)",
    "ledger_A": "Attended total (A)",
    "ledger_T": "Counted total (T)",
    "baseline_A": "Attended before the forecast",
    "baseline_T": "Counted before the forecast",
    "attended_future_weight": "Attended during the forecast",
    "counted_future_weight": "Counted during the forecast",
    "excluded_future_od_weight": "Approved OD excluded during the forecast",
    "threshold_pct": "Required percentage",
    "configured_minimum_pct": "Required percentage",
    "p": "Required share (p, fraction of 1)",
    "class_label": "Class type",
    "excluded_od_periods": "Approved OD excluded",
    "margin_periods": "Margin relative to the threshold",
    "safety_buffer_pp": "Safety buffer",
    "unrecorded_classes": "Unrecorded classes",
    "occurrence_id": "Scheduled class ID",
    "date": "Scheduled class date",
    "subject_id": "Subject",
    "counting_mode": "Attendance counting method",
    "missed_occurrence_weight": "Count added by a missed class",
    "required_periods": "Additional attendance needed",
    "as_of": "Date of recovery totals",
    "start_date": "Recovery start date",
    "through": "Last date checked for recovery",
    "passing_date": "First date meeting the threshold",
    "status": "Recovery outcome",
    "upcoming": "Upcoming classes",
    "attended_occurrences": "Classes counted toward recovery",
    "minimum_pct": "Minimum percentage for condonation",
    "eligibility_pct": "Percentage used for eligibility",
    "configured_fee_inr": "Condonation fee",
    "grounds": "Grounds for condonation",
    "requires_approval": "College approval required",
    "requires_certificate": "Certificate required",
    "next_class_skip_count": "Safe skips",
    "buffer_next_class_skip_count": "Safe skips with the safety buffer",
}

_ROUNDING_METHODS = {
    "half_up": "Halves round up",
    "floor": "Round down",
    "ceil": "Round up",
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


def _input_rows(
    inputs: Mapping[str, Any],
    subjects: Mapping[str, str],
    unit: str,
    prefix: str = "",
    *,
    metric: str = "",
    rules: RulePack | None = None,
    thresholds: tuple[Decimal, ...] = (),
) -> Iterator[tuple[str, str]]:
    for key, value in inputs.items():
        if value is None or isinstance(value, ScheduledClassList) or key in {"rounding", "digits"}:
            continue
        if key in {"buckets", "initial_totals", "ending_totals", "thresholds_pct"}:
            for bucket_id, totals in value.items():
                name = subjects.get(bucket_id, "Overall" if bucket_id == "aggregate" else bucket_id)
                group = prefix + (f"{name} · " if bucket_id != "aggregate" else "")
                if key == "buckets":
                    fields = totals
                elif key == "thresholds_pct":
                    fields = {"threshold_pct": totals}
                else:
                    stage = "At start" if key == "initial_totals" else "At end"
                    group += f"{stage} · "
                    fields = dict(zip(("A", "T"), totals, strict=True))
                yield from _input_rows(
                    fields, subjects, unit, group, metric=metric, rules=rules, thresholds=thresholds
                )
            continue

        suffix = ""
        if key in {"w", "class_weights"}:
            if key == "w" and metric in {"margin_theory_classes", "margin_lab_classes"}:
                kind = "theory" if metric == "margin_theory_classes" else "lab"
                label = f"{unit.capitalize()} per {kind} class"
            else:
                label = (
                    f"{unit.capitalize()} per class"
                    if key == "w"
                    else f"{unit.capitalize()} per upcoming class, in order"
                )
            if not value:
                continue
        else:
            label = _INPUT_LABELS[key]
            if (
                key == "threshold_pct"
                and metric.startswith("buffer_")
                and metric != "buffer_threshold_pct"
            ):
                label = "Required percentage with safety buffer"
            if key in {
                "A",
                "T",
                "ledger_A",
                "ledger_T",
                "baseline_A",
                "baseline_T",
                "attended_future_weight",
                "counted_future_weight",
                "excluded_future_od_weight",
                "excluded_od_periods",
                "margin_periods",
                "missed_occurrence_weight",
                "required_periods",
            }:
                singular = "class" if unit == "classes" else "period"
                suffix = f" {singular if value == 1 else unit}"
            elif key in {
                "threshold_pct",
                "configured_minimum_pct",
                "minimum_pct",
                "eligibility_pct",
            }:
                suffix = "%"
            elif key == "safety_buffer_pp":
                suffix = " percentage points"
            elif key == "configured_fee_inr":
                suffix = " INR"
            elif key in {
                "unrecorded_classes",
                "next_class_skip_count",
                "buffer_next_class_skip_count",
            }:
                suffix = f" {_class_word(value)}"
            elif key == "subject_id":
                value = subjects[value]
            elif key == "counting_mode":
                value = "By class" if value == "sessions" else "By period"
            elif key == "status":
                value = {
                    "found": "Recovery date found",
                    "already passing": "Already meeting the minimum",
                    "not before cutoff": "Not before the exam cutoff",
                    "not before horizon": "Not within the forecast horizon",
                    "unknown": "Not enough information",
                    "impossible": "Recovery is impossible",
                }.get(value, value)
        if key == "eligibility_pct":
            assert rules is not None
            yield (
                prefix + label,
                eligibility_trace_percentage(inputs["A"], inputs["T"], rules, thresholds),
            )
            continue
        yield prefix + label, _input_text(value) + suffix


def _percentage_line(
    trace: CalculationTrace, unit: str, rules: RulePack, thresholds: tuple[Decimal, ...]
) -> str:
    attended, counted = trace.inputs["A"], trace.inputs["T"]
    singular = "class" if unit == "classes" else "period"
    attended_unit = singular if attended == 1 else unit
    counted_unit = singular if counted == 1 else unit
    return (
        f"{attended} {attended_unit} attended ÷ {counted} {counted_unit} counted "
        f"× 100 · {eligibility_trace_percentage(attended, counted, rules, thresholds)}"
    )


def _rule_text(bucket: BucketResult, rules: RulePack) -> str:
    scope = "This subject" if rules.scope == "per_subject" else "Overall attendance"
    return f"{scope} must reach {number(bucket.threshold_pct)}%."


def _rounding_text(method: str, digits: int) -> str:
    if method == "exact":
        return "Uses the exact percentage"
    place = "place" if digits == 1 else "places"
    return f"{_ROUNDING_METHODS[method]} · {digits} decimal {place}"


def show_math(
    what: str,
    traces: Iterable[CalculationTrace],
    *,
    subjects: Mapping[str, str],
    rules: RulePack,
    bucket: BucketResult | None = None,
    explanation: str = "",
) -> None:
    """Show human-readable calculations, assumptions and named input rows."""
    items = list(traces)
    thresholds = tuple(
        dict.fromkeys(
            value
            for value in (
                rules.thresholds.aggregate_pct,
                rules.thresholds.theory_pct,
                rules.thresholds.lab_pct,
                rules.condonation.minimum_pct,
                *(
                    item.value
                    for item in items
                    if item.metric in {"threshold_pct", "buffer_threshold_pct"}
                ),
            )
            if isinstance(value, Decimal)
        )
    )
    key = f"math-{what}-{bucket.bucket_id}" if bucket is not None else f"math-{what}"
    with st.expander(f"Show the math for {plain_markdown(what)}", key=key):
        if explanation:
            st.write(explanation)
        unit = "classes" if rules.counting.mode == "sessions" else "periods"
        if bucket is not None:
            if bucket.display_pct is None:
                st.write("A percentage needs known attendance and at least one counted class.")
            elif bucket.quality == "estimate":
                for label, metric in (
                    ("Worst case", "worst_case_pct"),
                    ("Best case", "best_case_pct"),
                ):
                    trace = next((item for item in items if item.metric == metric), None)
                    if trace is not None and trace.value is not None:
                        st.write(f"{label} · {_percentage_line(trace, unit, rules, thresholds)}")
            else:
                trace = next(item for item in items if item.metric == "display_pct")
                st.write(_percentage_line(trace, unit, rules, thresholds))
            st.write(_rule_text(bucket, rules))
            if bucket.close_to_line:
                st.write(f"Safety buffer target · {number(bucket.buffer_threshold_pct)}%")
        elif items:
            st.write(items[0].formula)

        assumptions = dict.fromkeys(assumption for item in items for assumption in item.assumptions)
        if assumptions:
            st.write("**Assumptions**")
            for assumption in assumptions:
                st.write(f"- {plain_markdown(assumption)}")
        if bucket is not None and bucket.margin_periods is not None:
            st.write(
                f"Exact margin · {number(bucket.margin_periods)} {unit}. "
                "Subtract the threshold share of the counted total from the attended total."
            )
        case_labels = {
            "worst_case_pct": "Worst case · ",
            "best_case_pct": "Best case · ",
            "buffer_next_class_skip_count": "With safety buffer · ",
            "provisional_next_class_skip_count": "If OD is confirmed · ",
            "provisional_safe_skip_periods": "If OD is confirmed · ",
        }
        rounding = rules.rounding
        rows = dict.fromkeys(
            (
                ("Eligibility rounding", _rounding_text(rounding.eligibility, rounding.digits)),
                ("Display rounding", _rounding_text("half_up", rounding.display_digits)),
            )
        )
        for item in items:
            prefix = case_labels.get(item.metric, "")
            inputs = item.inputs
            if item.metric == "eligibility_pct" and item.value is not None:
                inputs = {**inputs, "eligibility_pct": item.value}
            rows.update(
                dict.fromkeys(
                    _input_rows(
                        inputs,
                        subjects,
                        unit,
                        prefix,
                        metric=item.metric,
                        rules=rules,
                        thresholds=thresholds,
                    )
                )
            )
            if (
                bucket is None
                and item.metric in _INPUT_LABELS
                and item.metric != "eligibility_pct"
                and item.value is not None
            ):
                rows.update(
                    dict.fromkeys(
                        _input_rows(
                            {item.metric: item.value},
                            subjects,
                            unit,
                            prefix,
                            metric=item.metric,
                            rules=rules,
                            thresholds=thresholds,
                        )
                    )
                )
        st.table(
            [
                {"Input": plain_markdown(label), "Value": plain_markdown(value)}
                for label, value in rows
            ],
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
                    st.write(
                        f"{occurrence.date:{DATE_FORMAT}} · {plain_markdown(subject)} · "
                        f"{periods} {unit}"
                    )
        if items:
            st.write(f"Rule and data source · {plain_markdown(items[0].source)}")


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
    estimated = bucket.quality == "estimate"
    if count is None:
        action = (
            "In the worst case, the remaining timetable has too few classes to reach the threshold."
            if estimated
            else "The remaining timetable has too few classes to reach the threshold."
        )
    else:
        attend = f"attend your next {count}{name} {_class_word(count)} to recover."
        short = bucket.short_by_classes
        if short is not None:
            deficit = f"short by about {short} {_class_word(short)}"
            action = (
                f"In the worst case, you're {deficit}: {attend}"
                if estimated
                else f"Short by about {short} {_class_word(short)}; {attend}"
            )
        elif estimated:
            action = f"In the worst case, {attend}"
        else:
            action = attend[0].upper() + attend[1:]
    if estimated and bucket.unrecorded_only_count is not None:
        action += (
            " If you attended the unrecorded classes, update your attendance to see "
            "whether you already meet the threshold."
        )
    return action


def _action(bucket: BucketResult, subject: str | None, skip_count: int | None) -> str:
    if bucket.od_confirmation_needed:
        return "Safe skips · 0 until your OD is confirmed."
    if bucket.threshold_met is False:
        return _recovery_action(bucket, subject)
    if skip_count == 0:
        if bucket.quality == "estimate":
            return "In the worst-case estimate, you can't miss any class right now."
        return "You can't miss any class right now."
    if skip_count is not None:
        prefix = "In the worst-case estimate, you" if bucket.quality == "estimate" else "You"
        return f"{prefix} can miss your next {skip_count} scheduled {_class_word(skip_count)}."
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
        st.write(f"**{plain_markdown(heading)}**")
    attendance = attendance_text(bucket)
    if subject and bucket.threshold_met is False and not show_failure:
        st.error(attendance)
    else:
        st.write(attendance)
    st.write(f"Normal threshold · {number(bucket.threshold_pct)}%")
    if bucket.threshold_met is False:
        failure = _too_low(bucket, subject) if show_failure else ""
        if bucket.in_condonation_band and show_condonation:
            st.warning(plain_markdown(f"{failure} {_condonation(bucket, rules)}".strip()))
        elif failure:
            st.error(plain_markdown(failure))
    if bucket.threshold_met and bucket.status != "compliant" and bucket.status_reason:
        st.write(bucket.status_reason.capitalize() + ".")
    if show_action and not cutoff:
        st.write(plain_markdown(_action(bucket, subject, bucket.next_class_skip_count)))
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


def render_rule_note(rules: RulePack, *, compact: bool = False) -> None:
    """Keep policy uncertainties visible even when a calculation is unavailable."""
    items = unverified_items(rules)
    if items:
        with st.container(key="rule-note-compact" if compact else "rule-note"):
            if not compact:
                st.warning("Rules need confirmation", icon=":material/info:")
            with st.expander("Rules need confirmation" if compact else "Rule details"):
                for item in items:
                    st.write(f"- {plain_markdown(item)}")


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
    with st.container(border=True, key="recent-classes"):
        st.subheader(f"Since your last update ({state.snapshot.as_of:%d/%m})")
        st.write("Until you update these classes, the worst case counts them as missed.")
        if st.button("I attended all of these", type="primary"):
            _save_recent_classes(state, classes, "present")
        for item in classes:
            starts = times[item.occurrence_id.rpartition("@")[0]]
            label = f"{item.date:{DATE_FORMAT}} at {starts:%H:%M} · {subjects[item.subject_id]}"
            with st.container(horizontal=True, vertical_alignment="center"):
                st.write(plain_markdown(label))
                if st.button(
                    "I missed this",
                    key=f"missed_{state.semester.id}_{item.occurrence_id}",
                    help=f"Record this class as missed. {plain_markdown(label)}",
                ):
                    _save_recent_classes(state, (item,), "absent")


def render_dashboard(
    state: BackupState,
    result: DashboardResult,
    ledger: LedgerResult,
    schedule: Iterable[Occurrence],
    *,
    sample: bool = False,
) -> None:
    """Render the verdict and action above the dated attendance details."""
    rules = state.rule_pack
    names = bucket_names(state)
    subjects = {subject.id: subject.name for subject in state.timetable.subjects}
    by_id = {bucket.bucket_id: bucket for bucket in result.buckets}
    if rules.scope == "aggregate":
        ordered = list(result.buckets)
    else:
        in_order = [
            by_id[subject.id] for subject in state.timetable.subjects if subject.id in by_id
        ]
        ordered = [bucket for bucket in in_order if bucket.threshold_met is False]
        ordered.extend(bucket for bucket in in_order if bucket.threshold_met is not False)
    recovery = recovery_date(
        ledger,
        schedule,
        rules,
        result.evaluated_at,
        state.semester.exam_cutoff_date,
        subjects=state.timetable.subjects,
    )
    if not sample:
        st.caption(
            f"{plain_markdown(state.semester.label)} · As of {result.evaluated_at:{DATE_FORMAT}}"
        )
    if result.overall_status == "unknown" or any(
        bucket.quality == "unknown" or bucket.threshold_met is None for bucket in ordered
    ):
        summary, tone = "Not enough information", "warning"
    elif any(bucket.quality == "estimate" for bucket in ordered):
        summary, tone = "Estimate", "warning"
    elif recovery.status in {"not before cutoff", "impossible"} and any(
        bucket.threshold_met is False for bucket in ordered
    ):
        summary, tone = "Can't recover", "error"
    elif any(bucket.in_condonation_band for bucket in ordered):
        summary, tone = "Condonation band", "warning"
    elif result.overall_status == "below_minimum":
        summary, tone = "Below minimum", "error"
    elif result.overall_status == "conditional":
        summary, tone = "Conditional", "warning"
    elif any(bucket.close_to_line for bucket in ordered):
        summary, tone = "Close to the line", "warning"
    else:
        summary, tone = "Safe", ""
    focus = ordered[0] if rules.scope == "aggregate" and ordered else None
    headline = {
        "Safe": "You're above the minimum",
        "Close to the line": "You're close to the line",
        "Condonation band": "Condonation may be possible",
        "Below minimum": "Attendance is below the minimum",
        "Can't recover": "The normal minimum is out of reach by the cutoff",
        "Estimate": "Your attendance is an estimate",
        "Not enough information": "Not enough information yet",
        "Conditional": "Your result needs confirmation",
    }[summary]
    detail = "Your college confirms exam eligibility."
    estimate_caption = ""
    if focus is not None and focus.quality == "estimate":
        if focus.worst_case_pct is not None and focus.best_case_pct is not None:
            headline = f"{number(focus.worst_case_pct)}% – {number(focus.best_case_pct)}%"
        if focus.unrecorded_only_count is not None:
            count = focus.unrecorded_only_count
            estimate_caption = f"Estimate · {count} unrecorded {_class_word(count)}"
        else:
            estimate_caption = "Estimate"
    if focus is not None and focus.threshold_met is False:
        detail = _too_low(focus, None)
        if focus.in_condonation_band:
            detail += f" {_condonation(focus, rules)}"
    elif focus is not None and focus.status_reason and focus.status != "compliant":
        detail = focus.status_reason.capitalize() + "."
    if focus is not None and focus.od_confirmation_needed:
        detail += " " + _action(focus, None, focus.next_class_skip_count)
    normal_trace = next(
        (trace for trace in result.traces if trace.metric == "next_class_skip_count"), None
    )
    upcoming = normal_trace.inputs.get("upcoming") if normal_trace is not None else None
    if (
        summary in {"Safe", "Close to the line"}
        and bool(ordered)
        and all(bucket.threshold_met is True and bucket.quality == "exact" for bucket in ordered)
        and not any(bucket.od_confirmation_needed for bucket in ordered)
        and result.next_class_skip_count == 0
    ):
        summary, tone = "Above the minimum", "warning"
        if isinstance(upcoming, ScheduledClassList) and upcoming.occurrences:
            periods = upcoming.occurrences[0].scheduled_periods
            period_word = "period" if periods == 1 else "periods"
            headline = "You can't miss the next class"
            detail = (
                f"Your next class is {periods} {period_word}. Missing it would put you "
                "below the normal minimum."
            )
        else:
            headline = "You're above the minimum"
    status_card(summary, headline, detail, tone, focus, estimate_caption=estimate_caption)
    recovery_value = (
        f"{recovery.date:{DATE_FORMAT}}"
        if recovery.date is not None
        else "Already passing"
        if recovery.status == "already passing"
        else "Unknown"
        if recovery.status == "unknown"
        else "Not available"
    )
    if focus is not None:
        show_math("current attendance", focus.traces, subjects=subjects, bucket=focus, rules=rules)
        if (
            focus.quality == "estimate"
            and focus.worst_case_pct is not None
            and focus.best_case_pct is not None
        ):
            attendance_value = f"{number(focus.worst_case_pct)}–{number(focus.best_case_pct)}%"
            attendance_detail = "worst – best case"
        else:
            attendance_value = attendance_text(focus).removeprefix("Attendance · ")
            attendance_detail = ""
        with st.container(key="overview-metrics"):
            first, second, third = st.columns(3)
            with first:
                metric_tile("Attendance", attendance_value, attendance_detail)
                show_math(
                    "attendance tile", focus.traces, subjects=subjects, bucket=focus, rules=rules
                )
            with second:
                metric_tile(
                    "Classes you can miss",
                    number(result.next_class_skip_count),
                    "Worst case estimate" if focus.quality == "estimate" else "",
                )
                provisional = focus.provisional_next_class_skip_count
                show_math(
                    "classes you can miss",
                    [*result.traces, *focus.traces],
                    subjects=subjects,
                    rules=rules,
                    explanation=(
                        f"If OD is confirmed, the provisional allowance is {provisional} "
                        f"scheduled {_class_word(provisional)}."
                        if focus.od_confirmation_needed and provisional is not None
                        else ""
                    ),
                )
            with third:
                metric_tile(
                    "Recovery date",
                    recovery_value,
                    "Worst case estimate" if focus.quality == "estimate" else "",
                    nowrap=recovery.date is not None,
                )
                show_math(
                    "recovery date tile",
                    [
                        recovery.trace,
                        *(item.trace for item in recovery.requirements),
                        *(focus.traces if focus.threshold_met is False else ()),
                    ],
                    subjects=subjects,
                    rules=rules,
                    explanation=(
                        f"{recovery.reason} {_action(focus, None, focus.next_class_skip_count)}"
                        if focus.threshold_met is False
                        else recovery.reason
                    ),
                )
    elif headline == "You can't miss the next class":
        show_math("next scheduled class", result.traces, subjects=subjects, rules=rules)
    render_rule_note(rules, compact=True)

    def render_bucket(bucket: BucketResult) -> None:
        name = names[bucket.bucket_id]
        subject = name if rules.scope == "per_subject" else None
        detail = _action(bucket, subject, bucket.next_class_skip_count)
        if bucket.threshold_met is False:
            detail = _too_low(bucket, subject) + " " + detail
            if bucket.in_condonation_band:
                detail += " " + _condonation(bucket, rules)
        elif bucket.status_reason and bucket.status != "compliant":
            detail = bucket.status_reason.capitalize() + ". " + detail
        if bucket.od_confirmation_needed and bucket.provisional_next_class_skip_count is not None:
            provisional = bucket.provisional_next_class_skip_count
            detail += (
                f" If OD is confirmed, the provisional allowance is {provisional} "
                f"scheduled {_class_word(provisional)}."
            )
        subject_card(name, bucket, attendance_text(bucket), detail)
        show_math(name, bucket.traces, subjects=subjects, bucket=bucket, rules=rules)

    if rules.scope == "per_subject":
        st.subheader("Subjects")
        items = iter(ordered)
        for first_bucket in items:
            first_column, second_column = st.columns(2)
            with first_column:
                tone = "error" if first_bucket.threshold_met is False else "normal"
                with st.container(border=True, key=f"subject-{tone}-{first_bucket.bucket_id}"):
                    render_bucket(first_bucket)
            second_bucket = next(items, None)
            if second_bucket is not None:
                with second_column:
                    tone = "error" if second_bucket.threshold_met is False else "normal"
                    with st.container(border=True, key=f"subject-{tone}-{second_bucket.bucket_id}"):
                        render_bucket(second_bucket)
        metric_tile("Recovery date", recovery_value, nowrap=recovery.date is not None)
        show_math(
            "recovery date tile",
            [recovery.trace, *(requirement.trace for requirement in recovery.requirements)],
            subjects=subjects,
            rules=rules,
            explanation=recovery.reason,
        )

    for warning in result.warnings:
        if not any(warning.startswith(f"{bucket.bucket_id}: ") for bucket in result.buckets):
            st.warning(plain_markdown(warning))
    render_recent_classes(state, ledger)
    if state.snapshot.quality != "exact" or any(bucket.A is None for bucket in result.buckets):
        st.write("**Message for your class in-charge**")
        st.code(class_in_charge_message(rules, result.evaluated_at), language=None, wrap_lines=True)
