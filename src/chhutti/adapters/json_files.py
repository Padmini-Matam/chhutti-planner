"""Serialize and validate the student's personal backup."""

from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Literal, Self

from pydantic import Field, field_serializer, model_validator

from chhutti.adapters._json import SCHEMA_VERSION, read_json, write_json
from chhutti.engine.models import (
    AttendanceRecord,
    AttendanceSnapshot,
    LeavePlan,
    RulePack,
    Semester,
    StrictModel,
    Timetable,
)
from chhutti.engine.schedule import expand_schedule, validate_snapshot_date

BACKUP_KIND = "chhutti-backup"


class BackupState(StrictModel):
    """Student-owned state with a caller-supplied export timestamp."""

    schema_version: Literal[1] = SCHEMA_VERSION
    kind: Literal["chhutti-backup"] = BACKUP_KIND
    exported_at: datetime
    semester: Semester
    rule_pack: RulePack
    timetable: Timetable
    snapshot: AttendanceSnapshot
    records: list[AttendanceRecord] = Field(default_factory=list)
    leave_plans: list[LeavePlan] = Field(default_factory=list)

    @field_serializer("exported_at", when_used="json")
    def serialize_exported_at(self, value: datetime) -> datetime:
        """Encode aware timestamps in UTC, including sub-minute offsets."""
        return value.astimezone(UTC) if value.utcoffset() is not None else value

    @model_validator(mode="after")
    def check_references(self) -> Self:
        """Validate the state-level identities and unique record and plan IDs."""
        if self.timetable.semester_id != self.semester.id:
            raise ValueError("timetable.semester_id does not match semester.id")
        if (self.semester.rule_pack_id, self.semester.rule_pack_version) != (
            self.rule_pack.id,
            self.rule_pack.version,
        ):
            raise ValueError("semester rule-pack ID or version does not match rule_pack")
        if len({record.occurrence_id for record in self.records}) != len(self.records):
            raise ValueError("records contain duplicate occurrence IDs")
        if len({plan.id for plan in self.leave_plans}) != len(self.leave_plans):
            raise ValueError("leave_plans contain duplicate IDs")
        return self


def export_backup(state: BackupState) -> bytes:
    """Return deterministic UTF-8 JSON using the supplied state's timestamp."""
    return write_json(state, kind=BACKUP_KIND)


def scheduled_record_keys(
    semester: Semester, timetable: Timetable, rule_pack: RulePack, dates: Iterable[date]
) -> set[tuple[str, date, str]]:
    """Expand only dates with records and return the fields used to match them."""
    return {
        (occurrence.occurrence_id, occurrence.date, occurrence.subject_id)
        for day in set(dates)
        for occurrence in expand_schedule(semester, timetable, rule_pack, day, day)
    }


def import_backup(data: bytes) -> BackupState:
    """Return fully validated state or raise ValueError without changing state."""
    state = read_json(data, kind=BACKUP_KIND, model=BackupState)
    active_records = [
        (index, record)
        for index, record in enumerate(state.records)
        if record.status != "cancelled"
    ]
    occurrences = scheduled_record_keys(
        state.semester,
        state.timetable,
        state.rule_pack,
        (record.date for _, record in active_records),
    )
    for index, record in active_records:
        if (record.occurrence_id, record.date, record.subject_id) not in occurrences:
            raise ValueError(
                f"Invalid {BACKUP_KIND}: records.{index} does not match the schedule "
                "(unknown occurrence ID or mismatched date or subject)"
            )
    return state


def validate_restored_snapshot(state: BackupState, today: date) -> None:
    """Check the backup's opening snapshot against its own calendar and rule pack."""
    snapshot = state.snapshot
    # An unknown baseline carries no attendance figures and may mark a future semester start.
    if snapshot.quality != "unknown":
        try:
            validate_snapshot_date(state.semester, state.rule_pack, snapshot.as_of, today)
        except ValueError as error:
            raise ValueError(f"Invalid backup snapshot date. {error}") from error

    subjects = {subject.id for subject in state.timetable.subjects}
    # A per-subject setup has no subject buckets until a timetable is added.
    if not subjects and snapshot.quality == "unknown" and snapshot.scope == "aggregate":
        return
    if snapshot.scope != state.rule_pack.scope:
        raise ValueError("The backup snapshot's attendance scope does not match its rule pack.")
    if snapshot.scope == "per_subject" and any(
        bucket.subject_id not in subjects for bucket in snapshot.buckets
    ):
        raise ValueError("The backup snapshot contains a subject missing from its timetable.")
