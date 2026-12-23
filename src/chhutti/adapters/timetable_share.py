"""Share weekly class timetables and preview or apply them in memory."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, time
from typing import Literal, Self

from pydantic import Field, model_validator

from chhutti.adapters._json import SCHEMA_VERSION, read_json, write_json
from chhutti.adapters.json_files import BackupState, scheduled_record_keys
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    Semester,
    Slot,
    StrictModel,
    Subject,
    Timetable,
    UserText,
)

TIMETABLE_KIND = "chhutti-timetable"
_RESET_WARNING = "New semester: attendance will be reset"


class _SharedTimetable(StrictModel):
    schema_version: Literal[1] = SCHEMA_VERSION
    kind: Literal["chhutti-timetable"] = TIMETABLE_KIND
    timetable_id: UserText
    semester_id: UserText | None = None
    revision: int = Field(ge=1)
    college_label: UserText | None = None
    class_label: UserText | None = None
    timezone: UserText
    start_date: date
    end_date: date
    exam_cutoff_date: date
    subjects: list[Subject]
    slots: list[Slot]
    holidays: list[date]

    def to_timetable(self, semester_id: str) -> Timetable:
        return Timetable(
            schema_version=self.schema_version,
            id=self.timetable_id,
            revision=self.revision,
            semester_id=semester_id,
            subjects=self.subjects,
            slots=self.slots,
        )

    @model_validator(mode="after")
    def check_schedule(self) -> Self:
        if not self.start_date <= self.exam_cutoff_date <= self.end_date:
            raise ValueError(
                "semester dates must satisfy start_date <= exam_cutoff_date <= end_date"
            )
        self.to_timetable(semester_id="")
        return self


class SubjectPreview(Subject):
    """A subject with the weekly period total from its recurring slots."""

    periods_per_week: int


@dataclass(frozen=True)
class TimetablePreview:
    """Class timetable details that can be shown before applying an upload."""

    college_label: str | None
    class_label: str | None
    timezone: str
    start_date: date
    end_date: date
    exam_cutoff_date: date
    holidays: tuple[date, ...]
    subjects: tuple[SubjectPreview, ...]
    weekly_slot_count: int
    periods_per_week: int
    warning: str | None = None


@dataclass(frozen=True)
class TimetableApplyResult:
    """Replacement state and the personal data affected by the change."""

    state: BackupState
    dropped_records: int
    attendance_reset: bool = False
    dropped_leave_plans: int = 0
    dropped_snapshot_subject_ids: tuple[str, ...] = ()


def export_timetable(
    state: BackupState,
    *,
    college_label: str | None = None,
    class_label: str | None = None,
    semester_id: str | None = None,
) -> bytes:
    """Export a weekly timetable, optionally with an explicitly shared semester ID."""
    timetable, semester = state.timetable, state.semester
    # The semester calendar describes class-wide holidays. Personal
    # cancellations live in attendance records.
    shared = _SharedTimetable(
        timetable_id=timetable.id,
        semester_id=semester_id,
        revision=timetable.revision,
        college_label=college_label,
        class_label=class_label,
        timezone=semester.timezone,
        start_date=semester.start_date,
        end_date=semester.end_date,
        exam_cutoff_date=semester.exam_cutoff_date,
        subjects=timetable.subjects,
        slots=timetable.slots,
        holidays=semester.holidays,
    )
    return write_json(shared, kind=TIMETABLE_KIND, exclude_none=True)


def semester_reset_warning(
    current: Semester,
    start: date,
    end: date,
    cutoff: date,
    *,
    semester_id: str | None = None,
) -> str | None:
    """Flag a semester identity or date change that needs an attendance reset."""
    changed_id = semester_id is not None and semester_id != current.id
    changed_dates = (start, end, cutoff) != (
        current.start_date,
        current.end_date,
        current.exam_cutoff_date,
    )
    return _RESET_WARNING if changed_id or changed_dates else None


def _shared_semester_warning(current: Semester, shared: _SharedTimetable) -> str | None:
    return semester_reset_warning(
        current,
        shared.start_date,
        shared.end_date,
        shared.exam_cutoff_date,
        semester_id=shared.semester_id,
    )


def preview_timetable(data: bytes, state: BackupState | None = None) -> TimetablePreview:
    """Summarize a share and flag a semester change relative to the current state."""
    shared = read_json(data, kind=TIMETABLE_KIND, model=_SharedTimetable)
    periods_by_subject: Counter[str] = Counter()
    for slot in shared.slots:
        periods_by_subject[slot.subject_id] += slot.periods
    return TimetablePreview(
        college_label=shared.college_label,
        class_label=shared.class_label,
        timezone=shared.timezone,
        start_date=shared.start_date,
        end_date=shared.end_date,
        exam_cutoff_date=shared.exam_cutoff_date,
        holidays=tuple(shared.holidays),
        subjects=tuple(
            SubjectPreview(**subject.model_dump(), periods_per_week=periods_by_subject[subject.id])
            for subject in shared.subjects
        ),
        weekly_slot_count=len(shared.slots),
        periods_per_week=periods_by_subject.total(),
        warning=_shared_semester_warning(state.semester, shared) if state else None,
    )


def _slot_identity(slot: Slot) -> tuple[str, int, time]:
    return slot.subject_id, slot.weekday, slot.start_time


def _retain_records(
    state: BackupState, semester: Semester, timetable: Timetable
) -> list[AttendanceRecord]:
    if state.timetable.id != timetable.id:
        return []
    old_slots = {slot.id: _slot_identity(slot) for slot in state.timetable.slots}
    unchanged_slots = {
        slot.id for slot in timetable.slots if old_slots.get(slot.id) == _slot_identity(slot)
    }
    candidates = [
        record
        for record in state.records
        if record.occurrence_id.rpartition("@")[0] in unchanged_slots
    ]
    occurrences = scheduled_record_keys(
        semester, timetable, state.rule_pack, (record.date for record in candidates)
    )
    return [
        record
        for record in candidates
        if (record.occurrence_id, record.date, record.subject_id) in occurrences
    ]


def _unknown_snapshot(
    current: AttendanceSnapshot, as_of: date, subjects: list[Subject]
) -> AttendanceSnapshot:
    subject_ids = [subject.id for subject in subjects] if current.scope == "per_subject" else []
    return AttendanceSnapshot(
        as_of=as_of,
        scope="per_subject" if subject_ids else "aggregate",
        buckets=[AttendanceBucket(subject_id=subject_id) for subject_id in subject_ids or [None]],
        quality="unknown",
        source="Timetable replacement",
    )


def apply_timetable(
    state: BackupState, data: bytes, *, reset_attendance: bool = False
) -> TimetableApplyResult:
    """Replace the schedule and calendar, preserving personal data that still applies."""
    shared = read_json(data, kind=TIMETABLE_KIND, model=_SharedTimetable)
    warning = _shared_semester_warning(state.semester, shared)
    new_semester = warning is not None
    if warning and reset_attendance is not True:
        raise ValueError(f"{warning}. Pass reset_attendance=True to apply this timetable.")

    semester = Semester(
        id=state.semester.id if shared.semester_id is None else shared.semester_id,
        label=state.semester.label,
        start_date=shared.start_date,
        end_date=shared.end_date,
        exam_cutoff_date=shared.exam_cutoff_date,
        timezone=shared.timezone,
        rule_pack_id=state.semester.rule_pack_id,
        rule_pack_version=state.semester.rule_pack_version,
        holidays=shared.holidays,
    )
    timetable = shared.to_timetable(semester.id)
    snapshot = state.snapshot
    subject_ids = {subject.id for subject in timetable.subjects}
    dropped_subject_ids = tuple(
        bucket.subject_id
        for bucket in snapshot.buckets
        if bucket.subject_id is not None and bucket.subject_id not in subject_ids
    )
    leave_plans = state.leave_plans
    if new_semester:
        snapshot = _unknown_snapshot(snapshot, semester.start_date, timetable.subjects)
        records = []
        leave_plans = [
            plan
            for plan in leave_plans
            if semester.start_date <= plan.start_date and plan.end_date <= semester.end_date
        ]
    else:
        records = _retain_records(state, semester, timetable)
        if dropped_subject_ids:
            buckets = [bucket for bucket in snapshot.buckets if bucket.subject_id in subject_ids]
            snapshot = (
                snapshot.model_copy(update={"buckets": buckets})
                if buckets
                else _unknown_snapshot(snapshot, snapshot.as_of, timetable.subjects)
            )

    new_state = state.model_copy(
        update={
            "semester": semester,
            "timetable": timetable,
            "snapshot": snapshot,
            "records": records,
            "leave_plans": leave_plans,
        },
    ).model_copy(deep=True)
    return TimetableApplyResult(
        state=new_state,
        dropped_records=len(state.records) - len(records),
        attendance_reset=new_semester,
        dropped_leave_plans=len(state.leave_plans) - len(leave_plans),
        dropped_snapshot_subject_ids=dropped_subject_ids,
    )
