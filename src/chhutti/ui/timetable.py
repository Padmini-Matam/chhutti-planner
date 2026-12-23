"""Edit, preview, share and cancel classes in the session timetable."""

from datetime import date, time, timedelta
from hashlib import sha256
from uuid import uuid4

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from chhutti.adapters.json_files import BackupState, scheduled_record_keys
from chhutti.adapters.timetable_share import apply_timetable, export_timetable, preview_timetable
from chhutti.engine.models import AttendanceRecord, RulePack, Semester, Slot, Subject, Timetable
from chhutti.engine.schedule import expand_schedule, last_counted_day
from chhutti.ui._session import (
    DATE_FORMAT,
    DATE_INPUT_FORMAT,
    empty_state,
    json_upload,
    save_state,
    unknown_snapshot,
    widget_key,
)
from chhutti.ui.components import plain_markdown

_WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_COLUMNS = ["Subject", "Kind", "Weekday", "Start time", "End time", "Periods"]


def _render_import(state: BackupState | None, rule: RulePack) -> None:
    uploaded = json_upload("Import a .chhutti-timetable.json file", "timetable")
    if uploaded is None:
        return
    data = uploaded.getvalue()
    try:
        preview = preview_timetable(data, state)
    except ValueError as error:
        st.error(plain_markdown(str(error)))
        return
    st.write("Timetable preview")
    for label in (preview.college_label, preview.class_label):
        if label:
            st.text(label)
    st.caption(f"{preview.start_date:{DATE_FORMAT}} to {preview.end_date:{DATE_FORMAT}}")
    st.text(f"Exam cutoff · {preview.exam_cutoff_date:{DATE_FORMAT}} · {preview.timezone}")
    if preview.holidays:
        st.caption("Holidays · " + ", ".join(day.strftime(DATE_FORMAT) for day in preview.holidays))
    st.dataframe(
        [
            {
                "Subject": subject.name,
                "Kind": subject.kind,
                "Periods per week": subject.periods_per_week,
            }
            for subject in preview.subjects
        ],
        hide_index=True,
    )
    reset = False
    if preview.warning:
        st.warning(preview.warning)
        reset = st.checkbox(
            "Reset my attendance", key=widget_key("timetable", sha256(data).hexdigest())
        )
    if not st.button("Apply timetable", disabled=bool(preview.warning and not reset)):
        return
    if state is None:
        semester = Semester(
            id=uuid4().hex,
            label="My semester",
            start_date=preview.start_date,
            end_date=preview.end_date,
            exam_cutoff_date=preview.exam_cutoff_date,
            timezone=preview.timezone,
            rule_pack_id=rule.id,
            rule_pack_version=rule.version,
            holidays=list(preview.holidays),
        )
        initial = empty_state(semester, rule)
        result = apply_timetable(initial, data, reset_attendance=True)
    else:
        try:
            result = apply_timetable(state, data, reset_attendance=reset)
        except ValueError as error:
            st.error(plain_markdown(str(error)))
            return
    updated = result.state
    if updated.snapshot.quality == "unknown":
        updated = updated.model_copy(
            update={
                "snapshot": unknown_snapshot(
                    rule,
                    updated.snapshot.as_of,
                    updated.timetable.subjects,
                )
            }
        )
    message = "Timetable imported."
    if state and result.attendance_reset:
        message += " Attendance reset for the new semester."
        updated = updated.model_copy(
            update={
                "semester": updated.semester.model_copy(
                    update={"label": "My semester"},
                )
            }
        )
    if result.dropped_records or result.dropped_snapshot_subject_ids or result.dropped_leave_plans:
        message += " Entries that no longer match the timetable were removed."
    save_state(
        updated,
        message,
        "semester",
        "timetable",
        "snapshot",
        "cancellations",
        reset_evaluation=True,
    )


def _editor_rows(timetable: Timetable) -> pd.DataFrame:
    subjects = {subject.id: subject for subject in timetable.subjects}
    return pd.DataFrame(
        [
            (
                subjects[slot.subject_id].name,
                subjects[slot.subject_id].kind,
                _WEEKDAYS[slot.weekday],
                slot.start_time.isoformat(),
                slot.end_time.isoformat(),
                slot.periods,
            )
            for slot in timetable.slots
        ],
        columns=_COLUMNS,
    ).astype(dict.fromkeys(_COLUMNS[:-1], "string") | {"Periods": "Int64"})


def _read_rows(rows: pd.DataFrame, state: BackupState) -> Timetable:
    timetable = state.timetable
    counting = state.rule_pack.counting
    existing_subjects = {(subject.name, subject.kind): subject for subject in timetable.subjects}
    existing_slots = {
        (slot.subject_id, slot.weekday, slot.start_time): slot.id for slot in timetable.slots
    }
    extra_subjects = {session.subject_id for session in timetable.extra_sessions}
    previous_slot_subjects = {slot.subject_id for slot in timetable.slots}
    subjects = {
        subject.id: subject
        for subject in timetable.subjects
        if subject.id in extra_subjects or subject.id not in previous_slot_subjects
    }
    slots = []
    slot_keys = set()
    for row, values in enumerate(rows.itertuples(index=False, name=None), start=1):
        name, kind, day, start_text, end_text, periods = values
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Row {row} · Subject: enter a subject name.")
        if not isinstance(kind, str) or kind not in ("theory", "lab"):
            raise ValueError(f"Row {row} · Kind: choose theory or lab.")
        if not isinstance(day, str) or day not in _WEEKDAYS:
            raise ValueError(f"Row {row} · Weekday: choose a day of the week.")
        try:
            start = time.fromisoformat(start_text)
            end = time.fromisoformat(end_text)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Row {row} · Time: enter start and end times as HH:MM.") from error
        if start.tzinfo != end.tzinfo or start >= end:
            raise ValueError(f"Row {row} · Time: enter an end time later than the start time.")
        default = counting.default_lab_periods if kind == "lab" else counting.default_theory_periods
        weight = default if pd.isna(periods) else int(periods)
        if weight < 1:
            raise ValueError(f"Row {row} · Periods: enter at least one period.")
        subject_key = name.strip(), kind
        subject = existing_subjects.get(subject_key)
        if subject is None:
            subject = Subject(id=uuid4().hex, name=name.strip(), kind=kind)
            existing_subjects[subject_key] = subject
        subjects[subject.id] = subject
        weekday = _WEEKDAYS.index(day)
        slot_key = subject.id, weekday, start
        if slot_key in slot_keys:
            raise ValueError(f"Row {row} · Time: this class already starts at the same time.")
        slot_keys.add(slot_key)
        slots.append(
            Slot(
                id=existing_slots.get(slot_key) or uuid4().hex,
                subject_id=subject.id,
                weekday=weekday,
                start_time=start,
                end_time=end,
                periods=weight,
            )
        )
    try:
        return Timetable(
            schema_version=timetable.schema_version,
            id=timetable.id,
            revision=timetable.revision + 1,
            semester_id=timetable.semester_id,
            subjects=list(subjects.values()),
            slots=slots,
            extra_sessions=timetable.extra_sessions,
        )
    except (TypeError, ValidationError) as error:
        raise ValueError(
            "Check that classes on the same weekday have no overlapping times."
        ) from error


def _save_rows(rows: pd.DataFrame, state: BackupState) -> None:
    try:
        timetable = _read_rows(rows, state)
    except ValueError as error:
        st.error(plain_markdown(str(error)))
        return
    applicable = scheduled_record_keys(
        state.semester, timetable, state.rule_pack, (record.date for record in state.records)
    )
    records = [
        record
        for record in state.records
        if (record.occurrence_id, record.date, record.subject_id) in applicable
    ]
    snapshot = state.snapshot
    if state.rule_pack.scope == "per_subject":
        ids = {subject.id for subject in timetable.subjects}
        kept = [bucket for bucket in snapshot.buckets if bucket.subject_id in ids]
        snapshot = (
            snapshot.model_copy(update={"buckets": kept})
            if kept and snapshot.quality != "unknown"
            else unknown_snapshot(state.rule_pack, snapshot.as_of, timetable.subjects)
        )
    save_state(
        state.model_copy(update={"timetable": timetable, "snapshot": snapshot, "records": records}),
        "Timetable saved.",
        "timetable",
        "snapshot",
        "cancellations",
        reset_evaluation=st.session_state.get("sample_semester_id") == state.semester.id,
    )


def _render_add_class(state: BackupState) -> None:
    st.subheader("Add a class")
    with st.form(widget_key("timetable", "add_class")):
        subject = st.text_input("Subject")
        kind = st.selectbox("Kind", ["theory", "lab"])
        weekday = st.selectbox("Weekday", _WEEKDAYS)
        start = st.time_input("Start time", value=None)
        end = st.time_input("End time", value=None)
        periods = st.number_input(
            "Periods", min_value=1, value=None, help="Leave blank to use the rule pack's default."
        )
        submitted = st.form_submit_button("Add class")
    if submitted:
        row = pd.DataFrame(
            [
                (
                    subject,
                    kind,
                    weekday,
                    start and start.isoformat(),
                    end and end.isoformat(),
                    periods,
                )
            ],
            columns=_COLUMNS,
        )
        _save_rows(pd.concat([_editor_rows(state.timetable), row], ignore_index=True), state)


def render_timetable(state: BackupState | None, rule: RulePack | None) -> None:
    """Offer imported or manually entered weekly timetables and class-only export."""
    st.header("3. Timetable")
    with st.container(border=True):
        st.markdown("**Has a classmate already set up your class timetable? Import it**")
        st.caption("Import a shared .chhutti-timetable.json file to skip manual entry.")
        st.markdown("**Set it up once and share it with your class**")
        if state and state.timetable.subjects:
            try:
                data = export_timetable(state)
            except ValueError as error:
                st.error(plain_markdown(str(error)))
            else:
                st.download_button(
                    "Download class timetable",
                    data,
                    file_name="class.chhutti-timetable.json",
                    mime="application/json",
                    on_click="ignore",
                    icon=":material/share:",
                )
        else:
            st.caption("Save your classes to download the timetable for your classmates.")
        method = st.radio(
            "Timetable setup", ["Import a class timetable", "Enter or edit classes"], index=1
        )
    if rule is None:
        st.info("Choose your college rules first.", icon=":material/info:")
        return
    if method == "Import a class timetable":
        _render_import(state, rule)
    elif state:
        _render_add_class(state)
        st.subheader("Review and edit classes")
        st.caption(
            "Add one row per weekly class. Enter times as HH:MM and leave periods blank "
            "to use the rule pack's default."
        )
        with st.form(widget_key("timetable", "editor_form")):
            rows = st.data_editor(
                _editor_rows(state.timetable),
                key=widget_key("timetable", "editor"),
                num_rows="dynamic",
                hide_index=True,
                column_config={
                    "Subject": st.column_config.TextColumn(),
                    "Kind": st.column_config.SelectboxColumn(options=["theory", "lab"]),
                    "Weekday": st.column_config.SelectboxColumn(options=_WEEKDAYS),
                    "Start time": st.column_config.TextColumn(),
                    "End time": st.column_config.TextColumn(),
                    "Periods": st.column_config.NumberColumn(min_value=1, step=1),
                },
            )
            submitted = st.form_submit_button("Save timetable")
        if submitted:
            _save_rows(rows, state)
    else:
        st.info("Save the semester dates to enter your classes.", icon=":material/info:")


def render_cancellations(state: BackupState | None, today: date) -> None:
    """Add or remove a cancellation for a scheduled occurrence."""
    st.header("5. Cancellations")
    if state is None or not state.timetable.subjects:
        st.info("Add your classes to see the upcoming schedule.", icon=":material/info:")
        return
    semester, timetable, rule = state.semester, state.timetable, state.rule_pack
    last = last_counted_day(semester, rule)
    if last is None or today > last:
        st.info("There are no upcoming classes before the exam cutoff.", icon=":material/info:")
        return
    earliest = max(today, semester.start_date)
    start = st.date_input(
        "Show a week of classes from",
        earliest,
        min_value=earliest,
        max_value=last,
        format=DATE_INPUT_FORMAT,
        key=widget_key("cancellations", "week"),
    )
    classes = expand_schedule(
        semester,
        timetable,
        rule,
        start,
        start + timedelta(days=min(6, (last - start).days)),
    )
    if not classes:
        st.info("There are no scheduled classes in this week.", icon=":material/info:")
        return
    subjects = {subject.id: subject.name for subject in timetable.subjects}
    times = {
        session.id: session.start_time for session in [*timetable.slots, *timetable.extra_sessions]
    }
    records = {record.occurrence_id: record for record in state.records}
    labels = {}
    options = {item.occurrence_id: item for item in classes}
    for occurrence_id, item in options.items():
        starts = times[occurrence_id.rpartition("@")[0]]
        record = records.get(occurrence_id)
        suffix = " · Cancelled" if record and record.status == "cancelled" else ""
        labels[occurrence_id] = (
            f"{item.date:%a} {item.date:{DATE_FORMAT}} {starts:%H:%M} · "
            f"{subjects[item.subject_id]}{suffix}"
        )
    occurrence_id = st.selectbox(
        "Upcoming class",
        options,
        format_func=labels.__getitem__,
        key=widget_key("cancellations", "occurrence"),
    )
    selected = options[occurrence_id]
    record = records.get(occurrence_id)
    if selected.date <= state.snapshot.as_of and state.snapshot.quality != "unknown":
        st.caption("If this class affected your saved figures, ask for a corrected snapshot.")
    cancelled = record is not None and record.status == "cancelled"
    has_attendance = record is not None and not cancelled
    if has_attendance:
        st.caption("This class already has an attendance entry.")
    clicked = st.button(
        "Unmark cancellation" if cancelled else "Mark as cancelled", disabled=has_attendance
    )
    if clicked and not has_attendance:
        if cancelled:
            records.pop(occurrence_id)
        else:
            records[occurrence_id] = AttendanceRecord(
                occurrence_id=occurrence_id,
                date=selected.date,
                subject_id=selected.subject_id,
                status="cancelled",
            )
        save_state(
            state.model_copy(update={"records": list(records.values())}),
            "Cancellation removed." if cancelled else "Class marked as cancelled.",
        )
