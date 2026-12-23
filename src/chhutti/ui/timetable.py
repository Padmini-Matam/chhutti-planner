"""Edit, preview, share and cancel classes in the session timetable."""

from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from uuid import uuid4

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from chhutti.adapters.json_files import BackupState, export_backup, scheduled_record_keys
from chhutti.adapters.timetable_share import apply_timetable, export_timetable, preview_timetable
from chhutti.adapters.timetable_upload import (
    COLUMNS,
    WEEKDAYS,
    SpreadsheetValidationError,
    parse_timetable_rows,
    timetable_template,
    worksheet_names,
)
from chhutti.engine.models import (
    AttendanceRecord,
    ExtraSession,
    RulePack,
    Semester,
    Slot,
    Subject,
    Timetable,
    validate_user_text,
)
from chhutti.engine.schedule import expand_schedule, extra_weekly_conflicts, last_counted_day
from chhutti.ui._session import (
    DATE_FORMAT,
    DATE_INPUT_FORMAT,
    empty_state,
    finish_setup_step,
    json_upload,
    limited_upload,
    mark_setup_dirty,
    save_state,
    unknown_snapshot,
    widget_key,
)
from chhutti.ui.components import plain_markdown

_WEEKDAYS = list(WEEKDAYS)
_COLUMNS = list(COLUMNS)


def _confirm_replacement(state: BackupState | None, fingerprint: str) -> bool:
    if not state or not state.timetable.subjects:
        return True
    st.warning(
        "This will replace your saved timetable. Entries that no longer match may be removed."
    )
    return st.checkbox(
        "Replace my existing timetable", key=widget_key("timetable", f"replace_{fingerprint}")
    )


def _render_import(state: BackupState | None, rule: RulePack, *, advance: bool) -> None:
    uploaded = json_upload("Import a .chhutti-timetable.json file", "timetable")
    if uploaded is None:
        if advance:
            if state and state.timetable.subjects:
                finish_setup_step(advance=True)
                st.rerun()
            st.error("Import a class timetable or enter your classes first.")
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
        alt="Subjects and weekly periods in the imported timetable",
    )
    fingerprint = sha256(data).hexdigest()
    replace = _confirm_replacement(state, fingerprint)
    reset = False
    if preview.warning:
        st.warning(preview.warning)
        reset = st.checkbox(
            "Reset my attendance", key=widget_key("timetable", f"reset_{fingerprint}")
        )
    apply_clicked = st.button(
        "Apply timetable", disabled=not replace or bool(preview.warning and not reset)
    )
    if not (apply_clicked or advance):
        return
    if preview.warning and not reset:
        st.error("Select Reset my attendance before importing this timetable.")
        return
    if not replace:
        st.error("Confirm replacement of your existing timetable before importing.")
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
    if not _can_export(updated):
        return
    save_state(
        updated,
        message,
        "semester",
        "timetable",
        "snapshot",
        "cancellations",
        reset_evaluation=True,
        setup_saved=True,
        advance=advance,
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


def _read_rows(
    rows: pd.DataFrame,
    state: BackupState,
    *,
    preserve_unused_subjects: bool = True,
    remove_extra_ids: frozenset[str] = frozenset(),
) -> Timetable:
    timetable = state.timetable
    counting = state.rule_pack.counting
    existing_subjects = {(subject.name, subject.kind): subject for subject in timetable.subjects}
    existing_slots = {
        (slot.subject_id, slot.weekday, slot.start_time): slot.id for slot in timetable.slots
    }
    extra_sessions = [
        session for session in timetable.extra_sessions if session.id not in remove_extra_ids
    ]
    extra_subjects = {session.subject_id for session in extra_sessions}
    previous_slot_subjects = {slot.subject_id for slot in timetable.slots}
    subjects = {
        subject.id: subject
        for subject in timetable.subjects
        if subject.id in extra_subjects
        or (preserve_unused_subjects and subject.id not in previous_slot_subjects)
    }
    slots = []
    slot_keys = set()
    for row, values in enumerate(rows.itertuples(index=False, name=None), start=1):
        name, kind, day, start_text, end_text, periods = values
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Row {row} · Subject: enter a subject name.")
        try:
            validate_user_text(name)
        except ValueError as error:
            raise ValueError(f"Row {row} · Subject: {error}") from None
        if not isinstance(kind, str) or kind not in ("theory", "lab"):
            raise ValueError(f"Row {row} · Kind: choose theory or lab.")
        if not isinstance(day, str) or day not in _WEEKDAYS:
            raise ValueError(f"Row {row} · Weekday: choose a day of the week.")
        try:
            start = time.fromisoformat(start_text)
            end = time.fromisoformat(end_text)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Row {row} · Time: enter start and end times as HH:MM.") from error
        if start.tzinfo is not None or end.tzinfo is not None:
            raise ValueError(f"Row {row} · Time: enter local times without a UTC offset.")
        if start >= end:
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
            extra_sessions=extra_sessions,
        )
    except (TypeError, ValidationError) as error:
        raise ValueError(
            "Check that classes on the same weekday have no overlapping times."
        ) from error


def _state_with_timetable(state: BackupState, timetable: Timetable) -> BackupState:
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
    return state.model_copy(
        update={"timetable": timetable, "snapshot": snapshot, "records": records}
    )


def _can_export(state: BackupState) -> bool:
    try:
        # A future backup timestamp can include all six fractional second digits.
        export_backup(
            state.model_copy(update={"exported_at": datetime.now(UTC).replace(microsecond=999999)})
        )
        export_timetable(state)
    except ValueError:
        st.error(
            "This timetable would exceed the 256 KB backup or share limit. "
            "Reduce the number of classes or the length of subject names before saving."
        )
        return False
    return True


def _save_timetable(updated: BackupState, *, advance: bool = False, uploaded: bool = False) -> None:
    save_state(
        updated,
        "Timetable imported." if uploaded else "Timetable saved.",
        "timetable",
        "snapshot",
        "cancellations",
        reset_evaluation=st.session_state.get("sample_semester_id") == updated.semester.id,
        setup_saved=True,
        advance=advance,
    )


def _save_rows(rows: pd.DataFrame, state: BackupState, *, advance: bool = False) -> None:
    try:
        timetable = _read_rows(rows, state)
    except ValueError as error:
        st.error(plain_markdown(str(error)))
        return
    if advance and not timetable.subjects:
        st.error("Add at least one class before moving on.")
        return
    updated = _state_with_timetable(state, timetable)
    if _can_export(updated):
        _save_timetable(updated, advance=advance)


def _conflict_rows(
    conflicts: list[tuple[ExtraSession, Slot]], timetable: Timetable
) -> list[dict[str, str]]:
    names = {subject.id: subject.name for subject in timetable.subjects}
    return [
        {
            "Date": extra.date.strftime(DATE_FORMAT),
            "Extra class": names[extra.subject_id],
            "Extra start": extra.start_time.isoformat(),
            "Uploaded class": names[slot.subject_id],
            "Uploaded time": f"{slot.start_time:%H:%M}–{slot.end_time:%H:%M}",
        }
        for extra, slot in conflicts
    ]


def _render_spreadsheet(state: BackupState | None, *, advance: bool) -> None:
    st.subheader("Upload an Excel or CSV timetable")
    st.caption(
        "Download a template, replace the examples with your classes and keep the headers. "
        "Use full weekday names, theory or lab, 24-hour HH:MM times and a positive whole "
        "number of periods per class (including labs)."
    )
    with st.container(horizontal=True):
        st.download_button(
            "Download template (.xlsx)",
            timetable_template(".xlsx"),
            file_name="timetable-template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            on_click="ignore",
        )
        st.download_button(
            "Download template (.csv)",
            timetable_template(".csv"),
            file_name="timetable-template.csv",
            mime="text/csv",
            on_click="ignore",
        )
    if state is None:
        (st.error if advance else st.info)(
            "Save your semester dates before uploading your timetable."
        )
        return
    uploaded = limited_upload(
        "Upload timetable (.xlsx or .csv)", "timetable", field="spreadsheet", types=["xlsx", "csv"]
    )
    if uploaded is None:
        if advance:
            if state.timetable.subjects:
                finish_setup_step(advance=True)
                st.rerun()
            st.error("Upload a timetable or enter your classes first.")
        return
    data = uploaded.getvalue()
    fingerprint = sha256(data).hexdigest()
    try:
        names = worksheet_names(uploaded.name, data)
        sheet = None
        if len(names) > 1:
            sheet = st.selectbox(
                "Worksheet",
                names,
                index=names.index("Timetable") if "Timetable" in names else 0,
                key=widget_key("timetable", f"sheet_{fingerprint}"),
                on_change=mark_setup_dirty,
            )
        parsed = parse_timetable_rows(uploaded.name, data, sheet_name=sheet)
    except SpreadsheetValidationError as error:
        st.error("Fix these timetable problems and upload the corrected file.")
        for issue in error.issues:
            st.text(issue)
        if error.summary:
            st.text(error.summary)
        return
    except ValueError as error:
        st.error("Unable to import this timetable.")
        st.text(str(error))
        return

    fingerprint = sha256(data + (sheet or "").encode("utf-8")).hexdigest()
    rows = pd.DataFrame(parsed, columns=_COLUMNS)
    try:
        proposed = _read_rows(rows, state, preserve_unused_subjects=False)
    except ValueError as error:
        st.error(plain_markdown(str(error)))
        return
    st.subheader("Timetable preview")
    for day in _WEEKDAYS:
        classes = rows.loc[rows["Weekday"] == day].drop(columns="Weekday")
        if not classes.empty:
            st.write(day)
            st.dataframe(classes.sort_values("Start time"), hide_index=True, alt=f"{day} classes")
    replace = _confirm_replacement(state, fingerprint)
    conflicts, uncertain = extra_weekly_conflicts(state.semester, proposed, state.rule_pack)
    conflict_ids = {extra.id for extra, _ in conflicts}
    resolved = True
    if conflicts:
        st.warning(
            "These extra classes overlap uploaded weekly classes. "
            "Correct the upload or confirm their removal."
        )
        st.dataframe(
            _conflict_rows(conflicts, proposed),
            hide_index=True,
            alt="Overlapping extra and weekly classes",
        )
        resolved = st.checkbox(
            "Remove these conflicting extra classes and their attendance entries",
            key=widget_key("timetable", f"conflicts_{fingerprint}"),
        )
    if uncertain:
        st.warning(
            "These extra classes start before an uploaded class. Their end times are unknown, "
            "so confirm they finish before that class starts."
        )
        st.dataframe(
            _conflict_rows(uncertain, proposed),
            hide_index=True,
            alt="Extra classes with unknown end times",
        )
        resolution = st.radio(
            "Resolve these extra class times",
            [
                "These extra classes finish before the uploaded classes start",
                "Remove these extra classes and their attendance entries",
            ],
            index=None,
            key=widget_key("timetable", f"extra_times_{fingerprint}"),
        )
        resolved = resolved and resolution is not None
        if resolution == "Remove these extra classes and their attendance entries":
            conflict_ids.update(extra.id for extra, _ in uncertain)
    uploaded_subjects = {(row[0], row[1]) for row in parsed}
    subjects = {subject.id: subject for subject in state.timetable.subjects}
    extra_rows = [
        {
            "Subject": subjects[extra.subject_id].name,
            "Kind": subjects[extra.subject_id].kind,
            "Date": extra.date.strftime(DATE_FORMAT),
            "Start time": extra.start_time.isoformat(),
            "Periods": extra.periods,
        }
        for extra in state.timetable.extra_sessions
        if extra.id not in conflict_ids
        and (subjects[extra.subject_id].name, subjects[extra.subject_id].kind)
        not in uploaded_subjects
    ]
    keep_extra = True
    if extra_rows:
        st.warning(
            "These extra classes belong to subjects missing from your uploaded weekly timetable."
        )
        st.dataframe(extra_rows, hide_index=True, alt="Extra classes and their subjects to keep")
        keep_extra = st.checkbox(
            "Keep these extra classes and their subjects",
            key=widget_key("timetable", f"extra_{fingerprint}"),
        )
    if conflict_ids and resolved:
        proposed = _read_rows(
            rows, state, preserve_unused_subjects=False, remove_extra_ids=frozenset(conflict_ids)
        )
    updated = _state_with_timetable(state, proposed)
    exportable = _can_export(updated)
    confirmed = replace and keep_extra and resolved and exportable
    clicked = st.button("Use this timetable", disabled=not confirmed)
    if clicked and confirmed:
        _save_timetable(updated, uploaded=True)
    elif clicked or advance:
        st.error("Review the preview and select Use this timetable before moving on.")


def _render_add_class() -> tuple[pd.DataFrame | None, bool]:
    st.subheader("Add a class")
    key = widget_key("timetable", "add")
    subject = st.text_input("Subject", key=f"{key}_subject", on_change=mark_setup_dirty)
    kind = st.selectbox("Kind", ["theory", "lab"], key=f"{key}_kind", on_change=mark_setup_dirty)
    weekday = st.selectbox("Weekday", _WEEKDAYS, key=f"{key}_day", on_change=mark_setup_dirty)
    start = st.time_input("Start time", value=None, key=f"{key}_start", on_change=mark_setup_dirty)
    end = st.time_input("End time", value=None, key=f"{key}_end", on_change=mark_setup_dirty)
    periods = st.number_input(
        "Periods",
        min_value=1,
        value=None,
        help="Leave blank to use the rule pack's default.",
        key=f"{key}_periods",
        on_change=mark_setup_dirty,
    )
    submitted = st.button("Add class")
    if not (
        submitted
        or subject
        or start
        or end
        or periods
        or kind != "theory"
        or weekday != _WEEKDAYS[0]
    ):
        return None, False
    row = pd.DataFrame(
        [(subject, kind, weekday, start and start.isoformat(), end and end.isoformat(), periods)],
        columns=_COLUMNS,
    )
    return row, submitted


def render_timetable(
    state: BackupState | None, rule: RulePack | None, *, advance: bool = False
) -> None:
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
                    disabled=bool(st.session_state.get("setup_dirty")),
                )
        else:
            st.caption("Save your classes to download the timetable for your classmates.")
        method = st.radio(
            "Timetable setup",
            ["Import a class timetable", "Upload Excel or CSV", "Enter or edit classes"],
            index=2,
            key=widget_key("timetable", "method"),
            disabled=bool(st.session_state.get("setup_dirty")),
        )
    if rule is None:
        (st.error if advance else st.info)("Choose your college rules first.")
        return
    if method == "Import a class timetable":
        _render_import(state, rule, advance=advance)
    elif method == "Upload Excel or CSV":
        _render_spreadsheet(state, advance=advance)
    elif state:
        pending_row, add_clicked = _render_add_class()
        st.subheader("Review and edit classes")
        st.caption(
            "Add one row per weekly class. Enter times as HH:MM and leave periods blank "
            "to use the rule pack's default."
        )
        rows = st.data_editor(
            _editor_rows(state.timetable),
            key=widget_key("timetable", "editor"),
            alt="Weekly class timetable for editing subjects, times and periods",
            on_change=mark_setup_dirty,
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
        submitted = st.button("Save timetable")
        if add_clicked or submitted or advance:
            if (
                advance
                and pending_row is None
                and state.timetable.subjects
                and rows.equals(_editor_rows(state.timetable))
            ):
                finish_setup_step(advance=True)
                st.rerun()
            if pending_row is not None:
                rows = pd.concat([rows, pending_row], ignore_index=True)
            _save_rows(rows, state, advance=advance)
    else:
        (st.error if advance else st.info)("Save the semester dates to enter your classes.")


def render_cancellations(state: BackupState | None, today: date, *, advance: bool = False) -> None:
    """Add or remove a cancellation for a scheduled occurrence."""
    st.header("5. Cancellations")
    if state is None or not state.timetable.subjects:
        (st.error if advance else st.info)("Add your classes to see the upcoming schedule.")
        return
    if advance:
        finish_setup_step(advance=True)
        st.rerun()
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
            setup_saved=True,
        )
