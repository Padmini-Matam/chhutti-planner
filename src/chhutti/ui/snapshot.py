"""Collect exact, estimated or unknown attendance snapshots."""

from datetime import date
from typing import Literal

import streamlit as st
from pydantic import ValidationError

from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, PeriodRange
from chhutti.ui._session import save_state, validation_message, widget_key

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
    )
    maximum = st.number_input(
        f"{label} maximum",
        min_value=0,
        value=previous.maximum if previous else None,
        key=f"{key}_max",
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
        )
        total = st.number_input(
            "Total counted",
            min_value=0,
            value=bucket.counted_periods,
            key=f"{key}_total",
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


def render_snapshot(state: BackupState | None, today: date) -> None:
    """Edit a dated starting snapshot without changing it on invalid submission."""
    st.header("4. Starting attendance")
    if state is None:
        st.info("Save a semester to enter your starting attendance.")
        return
    rule = state.rule_pack
    if rule.scope == "per_subject" and not state.timetable.subjects:
        st.info("Add your subjects to the timetable first.")
        return
    snapshot = state.snapshot
    st.caption(f"Saved snapshot · {snapshot.quality.capitalize()} · {snapshot.as_of:%d %b %Y}")
    key = widget_key("snapshot", "fields")
    labels = list(_CHOICES)
    selection = st.radio(
        "What do you know about your attendance?",
        labels,
        index=list(_CHOICES.values()).index(snapshot.quality),
        key=f"{key}_quality",
    )
    quality = _CHOICES[selection]
    as_of = st.date_input(
        "Attendance as of",
        snapshot.as_of
        if snapshot.source != "Setup"
        else min(max(today, state.semester.start_date), state.semester.end_date),
        key=f"{key}_date",
        help="Include attendance through this date. A new snapshot replaces the saved figures.",
    )
    date_error = st.empty()
    if quality in ("estimate", "unknown"):
        st.write("Message for your class in-charge")
        day = as_of.isoformat() if as_of else "[date]"
        st.code(
            f"Could you please share my attended and total counted periods as of {day}, "
            "per subject or overall as applicable, including approved OD exclusions?",
            language=None,
            wrap_lines=True,
        )
    unit = "class sessions" if rule.counting.mode == "sessions" else "periods"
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
    with st.form(f"{key}_{quality}"):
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
        submitted = st.form_submit_button("Save attendance snapshot")
    if not submitted:
        return
    date_valid = as_of is not None and state.semester.start_date <= as_of <= state.semester.end_date
    if not date_valid:
        date_error.error("Choose an attendance date within the semester.")
    for placeholder, message in errors:
        placeholder.error(message)
    if errors or not date_valid:
        return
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
            state.model_copy(update={"snapshot": updated}), "Attendance snapshot saved.", "snapshot"
        )
