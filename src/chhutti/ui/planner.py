"""Collect a proposed leave and display its engine forecast."""

from collections.abc import Sequence
from datetime import date
from typing import Literal

import streamlit as st

from chhutti.adapters.json_files import BackupState
from chhutti.engine.ledger import LedgerResult
from chhutti.engine.models import (
    CalculationTrace,
    LeavePlan,
    MissedOccurrence,
    RecoveryResult,
    SimulationResult,
)
from chhutti.engine.schedule import Occurrence, last_counted_day
from chhutti.engine.simulate import simulate_leave
from chhutti.ui._session import DATE_FORMAT, DATE_INPUT_FORMAT
from chhutti.ui.dashboard import bucket_names, render_bucket, render_status, show_math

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
    approved = selection != "Personal" and st.checkbox("Approved", key=f"{key}_{selection}")
    if selection == "Medical":
        st.caption("Medical leave counts as absence. Condonation has its own requirements.")
    attend_until = st.date_input(
        "I’ll attend every class until (optional)",
        value=None,
        format=DATE_INPUT_FORMAT,
        key=f"{key}_until",
        help="Scheduled classes after this date and before your leave are treated as missed.",
    )
    inputs = (state.semester.id, evaluation_date, start, end, selection, approved, attend_until)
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
    unit: str,
) -> None:
    st.subheader(title)
    if not items:
        st.caption("No scheduled classes missed.")
        return
    for item in items:
        label = unit.removesuffix("es" if unit == "classes" else "s") if item.periods == 1 else unit
        st.write(f"{item.date:{DATE_FORMAT}} · {names[item.subject_id]} · {item.periods} {label}")
    show_math(traces[item.occurrence_id] for item in items)


def _recovery(recovery: RecoveryResult, names: dict[str, str], unit: str) -> None:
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
    st.caption(recovery.reason)
    if recovery.requirements:
        st.write(
            f"Additional attendance required as of {recovery.requirements_as_of:{DATE_FORMAT}}"
        )
        for requirement in recovery.requirements:
            name = names[requirement.bucket_id]
            periods = requirement.required_periods
            st.write(f"{name} · {'Unknown' if periods is None else f'{periods} {unit}'}")
    show_math([recovery.trace, *(requirement.trace for requirement in recovery.requirements)])


def _render_forecast(state: BackupState, result: SimulationResult, plan: LeavePlan) -> None:
    rules = state.rule_pack
    names = bucket_names(state)
    unit = "classes" if rules.counting.mode == "sessions" else "periods"
    end = result.post_leave or result.projected
    st.subheader("Projected result")
    render_status(end, rules, names, prefix="At the end of leave · ")
    if end.evaluated_at != result.projected.evaluated_at:
        render_status(result.projected, rules, names, prefix="At the exam cutoff · ")
    for warning in result.warnings:
        st.caption(warning)

    for before, after, projected in zip(
        result.baseline.buckets, end.buckets, result.projected.buckets, strict=True
    ):
        st.subheader(names[before.bucket_id])
        st.write(f"**Before · {result.baseline.evaluated_at:{DATE_FORMAT}}**")
        render_bucket(before, rules, include_capacity=False)
        st.write(f"**After leave · {end.evaluated_at:{DATE_FORMAT}}**")
        render_bucket(after, rules, include_capacity=False)
        if end.evaluated_at != result.projected.evaluated_at:
            st.write(f"**At the exam cutoff · {result.projected.evaluated_at:{DATE_FORMAT}}**")
            render_bucket(projected, rules, include_capacity=False)

    traces = {trace.inputs["occurrence_id"]: trace for trace in result.traces}
    subjects = {subject.id: subject.name for subject in state.timetable.subjects}
    _missed_classes(
        "Classes missed during leave", result.missed_occurrences, subjects, traces, unit
    )
    if plan.attend_until_date is not None:
        _missed_classes(
            "Absences before leave", result.pre_leave_missed_occurrences, subjects, traces, unit
        )
    if result.recovery is not None:
        _recovery(result.recovery, names, unit)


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
