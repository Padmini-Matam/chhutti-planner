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
SETUP_SECTIONS = {
    "Rules": "rules",
    "Semester": "semester",
    "Timetable": "timetable",
    "Starting attendance": "snapshot",
    "Cancellations": "cancellations",
    "Backup": "backup",
}
SETUP_STEPS = tuple(SETUP_SECTIONS)


def mark_setup_dirty() -> None:
    """Record an edit before any navigation callback is handled."""
    st.session_state.setup_dirty = True


def request_setup_navigation(kind: str, target: str) -> None:
    """Queue a step or page change until all widget callbacks have run."""
    st.session_state.setup_navigation_request = (kind, target)


def _apply_setup_navigation(kind: str, target: str) -> None:
    if kind == "step":
        st.session_state.setup_step = target
    else:
        st.session_state.navigation = target
        st.session_state.route = target


def process_setup_navigation() -> None:
    """Keep the active widgets mounted until the student saves or discards edits."""
    request = st.session_state.pop("setup_navigation_request", None)
    if request is None:
        return
    kind, target = request
    if st.session_state.get("setup_dirty"):
        st.session_state.setup_discard_destination = request
        if kind == "step":
            st.session_state.setup_step = st.session_state.setup_active_step
        else:
            st.session_state.navigation = "Setup"
        return
    st.session_state.pop("setup_discard_destination", None)
    _apply_setup_navigation(kind, target)


def confirm_setup_discard() -> None:
    """Discard only the current step's unsaved widget inputs after confirmation."""
    kind, target = st.session_state.pop("setup_discard_destination")
    section = SETUP_SECTIONS[st.session_state.setup_active_step]
    refresh_setup_widgets(section)
    st.session_state.setup_dirty = False
    _apply_setup_navigation(kind, target)


def refresh_setup_widgets(*sections: str) -> None:
    """Start new widget generations for replaced or discarded inputs."""
    for section in sections:
        key = f"generation_{section}"
        generation = st.session_state.get(key, 0)
        prefix = f"{section}_{generation}_"
        for widget in list(st.session_state):
            if widget.startswith(prefix):
                st.session_state.pop(widget, None)
        st.session_state[key] = generation + 1


def finish_setup_step(*, advance: bool = False, complete: bool = True) -> None:
    """Mark saved data and optionally advance after validation has succeeded."""
    step = st.session_state.setup_active_step
    if complete:
        st.session_state.setdefault("setup_completed", set()).add(step)
    st.session_state.setup_dirty = False
    st.session_state.pop("setup_discard_destination", None)
    if advance:
        index = SETUP_STEPS.index(step)
        if index == len(SETUP_STEPS) - 1:
            request_setup_navigation("page", "Overview")
        else:
            request_setup_navigation("step", SETUP_STEPS[index + 1])


def json_upload(label: str, section: str) -> UploadedFile | None:
    """Display the JSON limit enforced by the adapters."""
    return limited_upload(label, section, field="upload", types=["json"])


def limited_upload(
    label: str, section: str, *, field: str, types: list[str]
) -> UploadedFile | None:
    """Display the 256 KB limit enforced by the file adapters."""
    container = f"{section}-{field}-limited-upload"
    with st.container(key=container):
        # Streamlit's upload limit is integer MB. The adapters enforce 256 KB.
        st.html(
            f"<style>.st-key-{container} "
            "[data-testid='stFileUploaderDropzoneInstructions'] {display: none;}</style>"
        )
        uploaded = st.file_uploader(
            label,
            type=types,
            key=widget_key(section, field),
            on_change=mark_setup_dirty,
            max_upload_size=1,
        )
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
    setup_saved: bool = False,
    advance: bool = False,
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
    refresh_setup_widgets(*refresh)
    completed = st.session_state.setdefault("setup_completed", set())
    completed.difference_update(
        step for step, section in SETUP_SECTIONS.items() if section in refresh
    )
    if setup_saved:
        finish_setup_step(advance=advance)
    elif sample:
        st.session_state.setup_dirty = False
        st.session_state.pop("setup_discard_destination", None)
    st.rerun()


def confirm_sample_replacement(section: str) -> bool:
    """Require explicit confirmation before replacing any saved setup or custom rules."""
    if (
        st.session_state.get("setup_state") is None
        and st.session_state.get("custom_setup_rule") is None
        and not st.session_state.get("setup_dirty")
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
