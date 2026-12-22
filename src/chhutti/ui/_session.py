"""In-memory working state and widget resets for the setup page."""

from datetime import UTC, date, datetime
from uuid import uuid4

import streamlit as st
from pydantic import ValidationError
from streamlit.typing import UploadedFile

from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    RulePack,
    Semester,
    Subject,
    Timetable,
)

DATE_FORMAT = "%d/%m/%Y"
DATE_INPUT_FORMAT = "DD/MM/YYYY"


def json_upload(label: str, section: str) -> UploadedFile | None:
    """Display the JSON limit enforced by the adapters."""
    with st.container(key=f"{section}-json-upload"):
        # Streamlit's upload limit is integer MB. The adapters enforce 256 KB.
        st.html(
            f"<style>.st-key-{section}-json-upload "
            "[data-testid='stFileUploaderDropzoneInstructions'] {display: none;}</style>"
        )
        uploaded = st.file_uploader(label, type="json", key=widget_key(section, "upload"))
        st.write("Max 256 KB")
    return uploaded


def widget_key(section: str, field: str) -> str:
    """Separate widgets from old inputs after replacing a section's data."""
    generation = st.session_state.get(f"generation_{section}", 0)
    return f"{section}_{generation}_{field}"


def clear_prepared_backup() -> None:
    """Discard personal JSON prepared for an earlier run."""
    st.session_state.pop("prepared_backup", None)


def save_state(
    state: BackupState,
    message: str,
    *refresh: str,
    reset_evaluation: bool = False,
    sample: bool = False,
) -> None:
    """Keep a validated update in this session and refresh affected widgets."""
    previous = st.session_state.get("setup_state")
    if sample:
        st.session_state.sample_semester_id = state.semester.id
        st.session_state.pop("evaluation_override", None)
    elif reset_evaluation or (previous is not None and previous.semester.id != state.semester.id):
        st.session_state.pop("sample_semester_id", None)
        st.session_state.pop("evaluation_override", None)
    st.session_state.setup_state = state
    st.session_state.setup_notice = message
    clear_prepared_backup()
    st.session_state.pop("backup_downloaded_at", None)
    for section in refresh:
        key = f"generation_{section}"
        st.session_state[key] = st.session_state.get(key, 0) + 1
    st.rerun()


def confirm_sample_replacement(section: str) -> bool:
    """Require explicit confirmation before replacing any saved setup or custom rules."""
    if (
        st.session_state.get("setup_state") is None
        and st.session_state.get("custom_setup_rule") is None
    ):
        return True
    return st.checkbox(
        "Replace my semester with sample data",
        key=widget_key("semester", f"{section}_sample_reset"),
    )


def unknown_snapshot(rule: RulePack, as_of: date, subjects: list[Subject]) -> AttendanceSnapshot:
    """Create an unknown baseline, including subject buckets once they exist."""
    ids = [subject.id for subject in subjects] if rule.scope == "per_subject" else []
    return AttendanceSnapshot(
        as_of=as_of,
        scope="per_subject" if ids else "aggregate",
        buckets=[AttendanceBucket(subject_id=subject_id) for subject_id in ids or [None]],
        quality="unknown",
        source="Setup",
    )


def empty_state(semester: Semester, rule: RulePack) -> BackupState:
    """Start a semester with an empty timetable and unknown attendance."""
    return BackupState(
        exported_at=datetime.now(UTC),
        semester=semester,
        rule_pack=rule,
        timetable=Timetable(
            schema_version=1,
            id=uuid4().hex,
            revision=1,
            semester_id=semester.id,
            subjects=[],
        ),
        snapshot=unknown_snapshot(rule, semester.start_date, []),
    )


def validation_message(error: ValidationError) -> str:
    """Show validation messages without reproducing the student's input."""
    return "; ".join(
        issue["msg"].removeprefix("Value error, ")
        for issue in error.errors(include_input=False, include_url=False)
    )
