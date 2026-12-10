"""Serialize and validate the student's personal backup."""

from datetime import datetime
from typing import Literal, Self

from pydantic import Field, model_validator

from chhutti.adapters._json import SCHEMA_VERSION, read_json
from chhutti.engine.models import (
    AttendanceRecord,
    AttendanceSnapshot,
    LeavePlan,
    RulePack,
    Semester,
    StrictModel,
    Timetable,
)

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
    return state.model_dump_json().encode("utf-8")


def import_backup(data: bytes) -> BackupState:
    """Return fully validated state or raise ValueError without changing state."""
    return read_json(data, kind=BACKUP_KIND, model=BackupState)
