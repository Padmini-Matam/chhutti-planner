"""Collect a proposed leave and display its engine forecast."""

from collections.abc import Sequence
from datetime import date
from typing import Literal

import streamlit as st

from chhutti.adapters.json_files import BackupState
from chhutti.engine.ledger import OD_NOT_RECOGNISED, LedgerResult
from chhutti.engine.models import (
    CalculationTrace,
    LeavePlan,
    MissedOccurrence,
    RecoveryResult,
    RulePack,
    SimulationResult,
)
from chhutti.engine.schedule import Occurrence, last_counted_day
from chhutti.engine.simulate import simulate_leave
from chhutti.ui._session import DATE_FORMAT, DATE_INPUT_FORMAT
from chhutti.ui.dashboard import bucket_names, number, render_bucket, render_rule_note, show_math

_LEAVE_TYPES: dict[str, Literal["personal", "medical", "od"]] = {
    "Personal": "personal",
    "Medical": "medical",
    "OD": "od",
}


def _read_plan(state: BackupState, evaluation_date: date) -> LeavePlan | None:
    key = f"planner_{state.semester.id}"
    start = st.date_input("Leave start", value=None, format=DATE_INPUT_FORMAT, key=f"{key}_start")
    end = st.date_input("Leave end", value=None, format=DATE_INPUT_FORMAT, key=f"{key}_end")
    selection = st.selectbox("Leave type", list(_LEAVE_TYPES), key=f"{key}_type")
    approved = False
    certificate = False
    if selection == "OD":
        if state.rule_pack.od.enabled:
            approved = st.checkbox("Approved", key=f"{key}_od")
        else:
            st.warning(OD_NOT_RECOGNISED)
    if selection == "Medical":
        certificate = st.checkbox(
            "I have a medical certificate for these days", key=f"{key}_medical"
        )
        st.write(
            "Medical leave counts as absence. Your college decides whether to approve condonation."
        )
    attend_until = st.date_input(
        "I’ll attend every class until (optional)",
        value=None,
        format=DATE_INPUT_FORMAT,
        key=f"{key}_until",
    )
    st.caption(
        "Optional. Include this date: you'll attend every class up to and including it. "
        "Leave blank to assume full attendance before the leave."
    )
    inputs = (
        state.semester.id,
        evaluation_date,
        start,
        end,
        selection,
        approved,
        certificate,
        attend_until,
    )
    if st.button("Plan leave", type="primary"):
        st.session_state.planner_submission = inputs
    elif st.session_state.get("planner_submission") != inputs:
        st.session_state.pop("planner_submission", None)
        return None

    last = last_counted_day(state.semester, state.rule_pack)
    if start is None or end is None:
        st.error("Choose both a leave start and end date.")
    elif end < start:
        st.error("Leave end must be on or after leave start.")
    elif start <= evaluation_date:
        st.error(f"Leave must start after the as-of date ({evaluation_date:{DATE_FORMAT}}).")
    elif attend_until is not None and attend_until < evaluation_date:
        st.error(
            f"Attend-until must be on or after the as-of date ({evaluation_date:{DATE_FORMAT}})."
        )
    elif start < state.semester.start_date:
        st.error(f"Leave must start on or after {state.semester.start_date:{DATE_FORMAT}}.")
    elif last is None:
        st.error("This semester has no counted days before the exam cutoff.")
    elif end > last:
        st.error(
            f"Leave extends past the exam cutoff. The last counted day is {last:{DATE_FORMAT}}."
        )
    elif attend_until is not None and attend_until >= start:
        st.error("Attend-until overlaps the leave dates. Choose a date before leave starts.")
    elif any(start <= plan.end_date and plan.start_date <= end for plan in state.leave_plans):
        st.error("These dates overlap a leave plan in the loaded backup.")
    else:
        return LeavePlan(
            id="preview",
            start_date=start,
            end_date=end,
            leave_type=_LEAVE_TYPES[selection],
            approved=approved,
            attend_until_date=attend_until,
        )
    return None


def _missed_classes(
    title: str,
    items: Sequence[MissedOccurrence],
    names: dict[str, str],
    traces: dict[object, CalculationTrace],
    rules: RulePack,
) -> None:
    st.subheader(title)
    if not items:
        st.write("No scheduled classes missed.")
        return
    unit = "classes" if rules.counting.mode == "sessions" else "periods"
    for item in items:
        label = unit.removesuffix("es" if unit == "classes" else "s") if item.periods == 1 else unit
        st.write(f"{item.date:{DATE_FORMAT}} · {names[item.subject_id]} · {item.periods} {label}")
    show_math(
        title.lower(), (traces[item.occurrence_id] for item in items), subjects=names, rules=rules
    )


def _recovery(recovery: RecoveryResult, subjects: dict[str, str], rules: RulePack) -> None:
    st.subheader("Recovery")
    if recovery.date is not None:
        st.write(f"First recovery date · {recovery.date:{DATE_FORMAT}}")
    else:
        labels = {
            "already passing": "Already meeting the minimum at the end of leave",
            "not before cutoff": "Not before the exam cutoff",
            "not before horizon": "Not within the forecast",
            "impossible": "Impossible",
            "unknown": "Not enough information",
        }
        st.write(labels[recovery.status])
    st.write(recovery.reason)
    show_math(
        "recovery",
        [recovery.trace, *(requirement.trace for requirement in recovery.requirements)],
        subjects=subjects,
        rules=rules,
    )


def _cutoff_verdict(state: BackupState, result: SimulationResult) -> None:
    buckets = result.projected.buckets
    failed = next(
        (bucket for bucket in buckets if bucket.threshold_met_with_provisional_od is False), None
    )
    if failed is not None:
        threshold = f"{number(failed.threshold_pct)}%"
        subject = (
            f" in {bucket_names(state)[failed.bucket_id]}"
            if state.rule_pack.scope == "per_subject"
            else ""
        )
        estimate = " in the worst case" if failed.quality == "estimate" else ""
        st.error(
            f"❌ This leave would leave you below {threshold}{subject} "
            f"at the exam cutoff{estimate}."
        )
    elif not buckets or any(bucket.threshold_met is None for bucket in buckets):
        st.info("Confirm your attendance totals to check this leave against the exam cutoff.")
    elif not all(bucket.threshold_met_without_provisional_od for bucket in buckets):
        st.warning(
            "⚠ This leave meets the threshold at the exam cutoff only if your OD is confirmed."
        )
    else:
        st.success("✅ You can take this leave, if you attend every class after it")
    st.write(
        "This projection checks the attendance threshold. "
        "Only your college confirms exam eligibility."
    )


def _render_forecast(state: BackupState, result: SimulationResult, plan: LeavePlan) -> None:
    rules = state.rule_pack
    names = bucket_names(state)
    subjects = {subject.id: subject.name for subject in state.timetable.subjects}
    end = result.post_leave or result.projected
    st.subheader("Projected result")
    status, rule_note = st.columns([3, 2])
    with status:
        _cutoff_verdict(state, result)
    with rule_note:
        render_rule_note(rules)

    for title, dashboard, is_cutoff in (
        (
            f"Projected at exam cutoff ({result.projected.evaluated_at:%d/%m}), "
            "if you attend every remaining class",
            result.projected,
            True,
        ),
        ("Temporary dip right after leave", end, False),
    ):
        st.subheader(title)
        ordered = sorted(dashboard.buckets, key=lambda bucket: bucket.threshold_met is not False)
        condonation_bucket = next(
            (bucket for bucket in ordered if bucket.in_condonation_band), None
        )
        for bucket in ordered:
            name = names[bucket.bucket_id]
            subject = name if rules.scope == "per_subject" else None
            stage = "at the exam cutoff" if is_cutoff else "right after leave"
            render_bucket(
                bucket,
                rules,
                f"{name.lower() if subject is None else name} {stage}",
                subjects=subjects,
                subject=subject,
                show_condonation=bucket is condonation_bucket,
                cutoff=is_cutoff,
                heading=subject,
            )
    for warning in dict.fromkeys(result.warnings):
        if warning != OD_NOT_RECOGNISED and not any(
            warning.startswith(f"{bucket.bucket_id}: ") for bucket in result.projected.buckets
        ):
            st.write(warning)

    traces = {trace.inputs["occurrence_id"]: trace for trace in result.traces}
    _missed_classes(
        "Classes missed during leave", result.missed_occurrences, subjects, traces, rules
    )
    if plan.attend_until_date is not None:
        _missed_classes(
            "Absences before leave", result.pre_leave_missed_occurrences, subjects, traces, rules
        )
    if result.recovery is not None:
        _recovery(result.recovery, subjects, rules)


def render_planner(
    state: BackupState, ledger: LedgerResult, schedule: Sequence[Occurrence]
) -> None:
    """Preview leave without applying the scenario to attendance records."""
    st.header("Leave planner")
    if plan := _read_plan(state, ledger.evaluated_at):
        result = simulate_leave(
            ledger,
            schedule,
            state.rule_pack,
            plan,
            ledger.evaluated_at,
            state.semester.exam_cutoff_date,
            subjects=state.timetable.subjects,
        )
        _render_forecast(state, result, plan)
