"""Share weekly class timetables and preview or apply them in memory."""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Literal, Self

from pydantic import Field, model_validator

from chhutti.adapters._json import SCHEMA_VERSION, read_json
from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import Semester, Slot, StrictModel, Subject, Timetable
from chhutti.engine.schedule import expand_schedule

TIMETABLE_KIND = "chhutti-timetable"


class _SharedTimetable(StrictModel):
    schema_version: Literal[1] = SCHEMA_VERSION
    kind: Literal["chhutti-timetable"] = TIMETABLE_KIND
    timetable_id: str
    revision: int = Field(ge=1)
    college_label: str | None = None
    class_label: str | None = None
    timezone: str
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


@dataclass(frozen=True)
class TimetableApplyResult:
    """Replacement state and the number of personal records it could not retain."""

    state: BackupState
    dropped_records: int


def export_timetable(
    state: BackupState, *, college_label: str | None = None, class_label: str | None = None
) -> bytes:
    """Return only the shared weekly timetable and class calendar as UTF-8 JSON."""
    timetable, semester = state.timetable, state.semester
    # The semester calendar describes class-wide holidays. Personal
    # cancellations live in attendance records.
    shared = _SharedTimetable(
        timetable_id=timetable.id,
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
    return shared.model_dump_json(exclude_none=True).encode("utf-8")


def preview_timetable(data: bytes) -> TimetablePreview:
    """Validate a share and summarize its recurring schedule without applying it."""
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
    )


def apply_timetable(state: BackupState, data: bytes) -> TimetableApplyResult:
    """Replace the schedule and calendar, preserving personal data that still applies."""
    shared = read_json(data, kind=TIMETABLE_KIND, model=_SharedTimetable)
    semester = Semester(
        id=state.semester.id,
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
    # Expand only dates with records so the work is bounded by the data in use.
    occurrences = {
        (occurrence.occurrence_id, occurrence.date, occurrence.subject_id)
        for day in {record.date for record in state.records}
        for occurrence in expand_schedule(semester, timetable, state.rule_pack, day, day)
    }
    records = [
        record
        for record in state.records
        if (record.occurrence_id, record.date, record.subject_id) in occurrences
    ]
    new_state = state.model_copy(
        update={"semester": semester, "timetable": timetable, "records": records},
    ).model_copy(deep=True)
    return TimetableApplyResult(state=new_state, dropped_records=len(state.records) - len(records))
