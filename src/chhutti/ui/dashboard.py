"""Show current attendance and render traced results shared with the planner."""

import json
from collections.abc import Iterable
from datetime import date
from decimal import Decimal

import streamlit as st

from chhutti.adapters.json_files import BackupState
from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import BucketResult, CalculationTrace, DashboardResult, RulePack
from chhutti.engine.rules import unverified_items
from chhutti.engine.schedule import Occurrence, expand_schedule
from chhutti.ui._session import DATE_FORMAT
from chhutti.ui.snapshot import class_in_charge_message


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


def _trace_input(value: object) -> str:
    if isinstance(value, date):
        return value.strftime(DATE_FORMAT)
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def show_math(traces: Iterable[CalculationTrace]) -> None:
    """Render formulas, inputs and policy sources for a group of displayed results."""
    with st.expander("Show the math"):
        for trace in traces:
            st.write(f"**{trace.metric.replace('_', ' ').capitalize()}**")
            st.write(f"Formula · `{trace.formula}`")
            st.write(f"Rule used · {trace.rule_path} ({trace.source})")
            st.write("Inputs")
            st.json(
                json.dumps(
                    {
                        "Overall" if key is None else key: value
                        for key, value in trace.inputs.items()
                    },
                    default=_trace_input,
                ),
                expanded=False,
            )
            st.caption("Assumptions · " + (" ".join(trace.assumptions) or "None recorded."))


def _condonation_label(fee: int | None, rules: RulePack) -> str:
    policy = rules.condonation
    grounds = "medical " if "medical" in policy.grounds else ""
    details = []
    if fee is not None:
        details.append(f"₹{fee} fee")
    if policy.requires_approval:
        details.append("needs approval")
    label = f"In the {grounds}condonation band"
    return f"{label} ({', '.join(details)})" if details else label


def _status(
    status: str, close_to_line: bool, in_band: bool, fee: int | None, rules: RulePack
) -> tuple[str, str]:
    if status == "below_minimum":
        return "Below minimum", "error"
    if status == "conditional" and in_band:
        return _condonation_label(fee, rules), "warning"
    if status == "compliant":
        if close_to_line:
            return "Close to the line", "warning"
        return "Safe", "success"
    return "Not enough information", "info"


def _limiting_buckets(result: DashboardResult) -> list[BucketResult]:
    if result.overall_status == "compliant":
        return [bucket for bucket in result.buckets if bucket.close_to_line]
    return [bucket for bucket in result.buckets if bucket.status == result.overall_status]


def render_status(
    result: DashboardResult, rules: RulePack, names: dict[str, str], *, prefix: str = ""
) -> None:
    """Show the overall result and identify the buckets that determine it."""
    limiting = _limiting_buckets(result)
    label, colour = _status(
        result.overall_status,
        bool(limiting),
        bool(limiting) and all(bucket.in_condonation_band for bucket in limiting),
        result.conditional_fee_inr,
        rules,
    )
    if rules.scope == "per_subject" and limiting:
        label += " · " + ", ".join(names[bucket.bucket_id] for bucket in limiting)
    if any(bucket.quality == "estimate" for bucket in limiting):
        label += " (worst-case estimate)"
    alert = {"success": st.success, "warning": st.warning, "error": st.error, "info": st.info}
    alert[colour](prefix + label)
    if "condonation band" in label:
        fees = [trace for trace in result.traces if trace.metric == "conditional_fee_inr"]
        if fees:
            show_math(fees)


def _number(value: Decimal | int | None) -> str:
    if value is None:
        return "Unknown"
    formatted = format(value, "f")
    return formatted.rstrip("0").rstrip(".") if "." in formatted else formatted


def render_bucket(bucket: BucketResult, rules: RulePack, *, include_capacity: bool = True) -> None:
    """Display a bucket's result with the engine traces behind its numbers."""
    traces = {trace.metric: trace for trace in bucket.traces}
    displayed = ["A", "T", "eligibility_pct", "threshold_pct"]
    if bucket.quality == "estimate":
        displayed.extend(("worst_case_pct", "best_case_pct"))
        if bucket.worst_case_pct is not None and bucket.best_case_pct is not None:
            st.write(
                f"Attendance estimate · {_number(bucket.worst_case_pct)}% (worst case) "
                f"to {_number(bucket.best_case_pct)}% (best case)"
            )
        else:
            st.write("Attendance estimate · worst case unknown")
    elif bucket.display_pct is not None:
        displayed.append("display_pct")
        st.write(f"Attendance · {_number(bucket.display_pct)}%")
    else:
        st.write("Attendance · Unknown")

    label, _ = _status(
        bucket.status,
        bucket.close_to_line,
        bucket.in_condonation_band,
        bucket.conditional_fee_inr,
        rules,
    )
    st.write(label)
    if bucket.status_reason:
        st.caption(bucket.status_reason)
    if bucket.conditional_fee_inr is not None:
        displayed.append("conditional_fee_inr")
    if bucket.in_condonation_band and rules.condonation.requires_certificate:
        st.caption("A certificate is required for condonation.")

    if include_capacity:
        unit = "classes" if rules.counting.mode == "sessions" else "periods"
        if bucket.margin_periods is None:
            st.write("Margin · Unknown")
        else:
            theory = traces["margin_theory_classes"].value
            lab = traces["margin_lab_classes"].value
            st.write(
                f"Margin · {_number(bucket.margin_periods)} {unit} "
                f"(≈ {_number(theory)} theory classes / {_number(lab)} labs)"
            )
            st.caption("Class equivalents use the rule pack’s default class weights.")
            displayed.extend(("margin_periods", "margin_theory_classes", "margin_lab_classes"))
        if bucket.safe_skip_periods is not None:
            st.write(f"Safe skips · {bucket.safe_skip_periods} {unit}")
            displayed.append("safe_skip_periods")
        elif bucket.next_class_skip_count is None:
            st.write("Safe skips · Unknown")
        if bucket.next_class_skip_count is not None:
            st.write(f"Next scheduled classes you can miss · {bucket.next_class_skip_count}")
            displayed.append("next_class_skip_count")

    if bucket.close_to_line:
        st.warning("Attendance meets the minimum but is below the safety buffer.")
        displayed.append("buffer_threshold_pct")
    show_math(traces[metric] for metric in displayed if metric in traces)


def render_rule_note(rules: RulePack) -> None:
    """Keep policy uncertainties visible even when a calculation is unavailable."""
    st.caption("**Not yet confirmed**")
    for item in unverified_items(rules) or ["No unconfirmed items are listed for these rules."]:
        st.caption(item)


def render_dashboard(state: BackupState, result: DashboardResult) -> None:
    """Render current attendance with the overall result first."""
    rules = state.rule_pack
    names = bucket_names(state)
    st.header("Dashboard")
    render_status(result, rules, names)
    st.caption(f"{state.semester.label} · As of {result.evaluated_at:{DATE_FORMAT}}")
    render_rule_note(rules)
    for warning in result.warnings:
        if not any(warning.startswith(f"{bucket.bucket_id}: ") for bucket in result.buckets):
            st.warning(warning)
    if any(bucket.quality != "exact" for bucket in result.buckets):
        st.write("**Message for your class in-charge**")
        st.write(class_in_charge_message(rules, result.evaluated_at))
    for bucket in result.buckets:
        st.subheader(names[bucket.bucket_id])
        render_bucket(bucket, rules)
