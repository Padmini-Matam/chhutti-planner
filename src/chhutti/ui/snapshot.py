"""Collect exact, estimated or unknown attendance snapshots."""

from datetime import date
from typing import Literal

import streamlit as st
from pydantic import ValidationError

from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, PeriodRange, RulePack
from chhutti.engine.schedule import last_counted_day, validate_snapshot_date
from chhutti.ui._session import (
    DATE_FORMAT,
    DATE_INPUT_FORMAT,
    finish_setup_step,
    mark_setup_dirty,
    save_state,
    validation_message,
    widget_key,
)

_Quality = Literal["exact", "estimate", "unknown"]
_CHOICES: dict[str, _Quality] = {
    "I know my numbers": "exact",
    "Roughly": "estimate",
    "I don't know": "unknown",
}


def _range_values(
    label: str, previous: PeriodRange | None, key: str
) -> tuple[int | None, int | None]:
    minimum = st.number_input(
        f"{label} minimum",
        min_value=0,
        value=previous.minimum if previous else None,
        key=f"{key}_min",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    maximum = st.number_input(
        f"{label} maximum",
        min_value=0,
        value=previous.maximum if previous else None,
        key=f"{key}_max",
        on_change=mark_setup_dirty,
        persist_state="session",
    )
    return minimum, maximum


def _range(label: str, values: tuple[int | None, int | None]) -> PeriodRange:
    minimum, maximum = values
    if minimum is None or maximum is None:
        raise ValueError(f"Enter both ends of the {label.lower()} range.")
    try:
        return PeriodRange(minimum=minimum, maximum=maximum)
    except ValidationError as error:
        raise ValueError(f"The {label.lower()} maximum must be at least the minimum.") from error


def _bucket_fields(bucket: AttendanceBucket, quality: _Quality, key: str) -> AttendanceBucket:
    if quality == "unknown":
        return AttendanceBucket(subject_id=bucket.subject_id)
    if quality == "exact":
        attended = st.number_input(
            "Attended",
            min_value=0,
            value=bucket.attended_periods,
            key=f"{key}_attended",
            on_change=mark_setup_dirty,
            persist_state="session",
        )
        total = st.number_input(
            "Total counted",
            min_value=0,
            value=bucket.counted_periods,
            key=f"{key}_total",
            on_change=mark_setup_dirty,
            persist_state="session",
        )
        if attended is None or total is None:
            raise ValueError("Enter both attended and total counted values.")
        try:
            return AttendanceBucket(
                subject_id=bucket.subject_id,
                attended_periods=attended,
                counted_periods=total,
            )
        except ValidationError as error:
            raise ValueError("Attended cannot be greater than total counted.") from error
    attended_values = _range_values("Attended", bucket.attended_range, f"{key}_attended")
    total_values = _range_values("Total counted", bucket.counted_range, f"{key}_total")
    attended_range = _range("Attended", attended_values)
    total_range = _range("Total counted", total_values)
    try:
        return AttendanceBucket(
            subject_id=bucket.subject_id,
            attended_range=attended_range,
            counted_range=total_range,
        )
    except ValidationError as error:
        raise ValueError("The lowest attended estimate cannot exceed the highest total.") from error


def class_in_charge_message(rule: RulePack, as_of: date | None) -> str:
    """Build a request for confirmed attendance figures."""
    day = as_of.strftime(DATE_FORMAT) if as_of else "[date]"
    unit = "classes" if rule.counting.mode == "sessions" else "periods"
    scope = "overall" if rule.scope == "aggregate" else "per subject"
    od = ", including approved OD exclusions" if rule.od.enabled else ""
    return f"Could you please share my attended and total counted {unit} {scope} as of {day}{od}?"


def render_snapshot(state: BackupState | None, today: date, *, advance: bool = False) -> None:
    """Edit a dated starting snapshot without changing it on invalid submission."""
    st.header("4. Starting attendance")
    if state is None:
        (st.error if advance else st.info)("Save a semester to enter your starting attendance.")
        return
    rule = state.rule_pack
    if rule.scope == "per_subject" and not state.timetable.subjects:
        (st.error if advance else st.info)("Add your subjects to the timetable first.")
        return
    snapshot = state.snapshot
    st.caption(f"Saved snapshot · {snapshot.quality.capitalize()} · {snapshot.as_of:{DATE_FORMAT}}")
    key = widget_key("snapshot", "fields")
    labels = list(_CHOICES)
    selection = st.radio(
        "What do you know about your attendance?",
        labels,
        index=list(_CHOICES.values()).index(snapshot.quality),
        key=f"{key}_quality",
        on_change=mark_setup_dirty,
    )
    quality = _CHOICES[selection]
    last = last_counted_day(state.semester, rule)
    as_of = st.date_input(
        "Attendance as of",
        min(max(today, state.semester.start_date), last)
        if snapshot.source == "Setup" and last is not None
        else snapshot.as_of,
        key=f"{key}_date",
        on_change=mark_setup_dirty,
        format=DATE_INPUT_FORMAT,
        help="Include attendance through this date. A new snapshot replaces the saved figures.",
    )
    date_error = st.empty()
    unit = "classes" if rule.counting.mode == "sessions" else "periods"
    if quality in ("estimate", "unknown"):
        st.write("Message for your class in-charge")
        st.code(class_in_charge_message(rule, as_of), language=None, wrap_lines=True)
    st.caption(f"Enter figures in {unit}, using the same units your college counts.")

    existing = {bucket.subject_id: bucket for bucket in snapshot.buckets}
    targets = (
        [(None, "Overall")]
        if rule.scope == "aggregate"
        else [
            (subject.id, f"{subject.name} ({subject.kind})") for subject in state.timetable.subjects
        ]
    )
    buckets = []
    errors = []
    for index, (subject_id, label) in enumerate(targets):
        bucket_key = f"{key}_{quality}_{index}"
        with st.container():
            if quality != "unknown":
                st.text(label)
            previous = existing.get(subject_id) or AttendanceBucket(subject_id=subject_id)
            try:
                buckets.append(_bucket_fields(previous, quality, bucket_key))
            except ValueError as error:
                errors.append((st.empty(), str(error)))
    submitted = st.button("Save attendance snapshot") or advance
    if not submitted:
        return
    for placeholder, message in errors:
        placeholder.error(message)
    if as_of is None:
        date_error.error("Choose an attendance date.")
        return
    try:
        validate_snapshot_date(state.semester, rule, as_of, today)
    except ValueError as error:
        date_error.error(str(error))
        return
    if errors:
        return
    if advance and not st.session_state.get("setup_dirty") and snapshot.source != "Setup":
        finish_setup_step(advance=True)
        st.rerun()
    try:
        updated = AttendanceSnapshot(
            as_of=as_of,
            scope=rule.scope,
            buckets=buckets,
            quality=quality,
            source="Student entry",
        )
    except ValidationError as error:
        st.error(validation_message(error))
    else:
        save_state(
            state.model_copy(update={"snapshot": updated}),
            "Attendance snapshot saved.",
            "snapshot",
            reset_evaluation=st.session_state.get("sample_semester_id") == state.semester.id,
            setup_saved=True,
            advance=advance,
        )
