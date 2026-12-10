"""Privacy, preview validation, and safe timetable replacement."""

import json
from datetime import date

import pytest

from chhutti.adapters.json_files import BackupState, export_backup
from chhutti.adapters.timetable_share import apply_timetable, export_timetable, preview_timetable


def test_share_contains_only_class_fields(backup_state: BackupState) -> None:
    data = export_timetable(backup_state).decode()
    wire = json.loads(data)
    assert wire.keys() == {
        "schema_version",
        "kind",
        "timetable_id",
        "revision",
        "timezone",
        "start_date",
        "end_date",
        "exam_cutoff_date",
        "subjects",
        "slots",
        "holidays",
    }
    assert wire["kind"] == "chhutti-timetable"
    assert wire["schema_version"] == 1
    assert wire["timetable_id"] == backup_state.timetable.id
    assert wire["revision"] == 2
    for private_value in (
        backup_state.semester.id,
        backup_state.snapshot.source,
        backup_state.timetable.extra_sessions[0].id,
        backup_state.leave_plans[0].id,
        *(record.occurrence_id for record in backup_state.records),
        backup_state.records[0].note,
        '"approved"',
        '"cancelled"',
        '"attended_periods"',
        '"records"',
        '"leave_plans"',
    ):
        assert private_value not in data


def test_preview_summarizes_weekly_periods_without_changes(backup_state: BackupState) -> None:
    before = export_backup(backup_state)
    data = export_timetable(backup_state, college_label="Test College", class_label="A")
    preview = preview_timetable(data)

    assert (preview.college_label, preview.class_label) == ("Test College", "A")
    assert preview.weekly_slot_count == 2
    assert preview.periods_per_week == 4
    assert [(subject.kind, subject.periods_per_week) for subject in preview.subjects] == [
        ("theory", 1),
        ("lab", 3),
    ]
    assert preview.start_date == backup_state.semester.start_date
    assert preview.end_date == backup_state.semester.end_date
    assert preview.exam_cutoff_date == backup_state.semester.exam_cutoff_date
    assert preview.timezone == "Asia/Kolkata"
    assert preview.holidays == (date(2026, 9, 21),)
    assert export_backup(backup_state) == before


def test_apply_keeps_personal_state_and_removes_unmatched_records(
    backup_state: BackupState,
) -> None:
    before = export_backup(backup_state)
    data = json.loads(export_timetable(backup_state))
    data["timetable_id"] = "replacement-timetable"
    data["revision"] = 5
    data["holidays"] = ["2026-09-08"]
    data["end_date"] = "2026-12-20"

    result = apply_timetable(backup_state, json.dumps(data).encode())
    updated = result.state

    assert updated.timetable.id == "replacement-timetable"
    assert updated.timetable.revision == 5
    assert updated.timetable.slots == backup_state.timetable.slots
    assert updated.timetable.extra_sessions == []
    assert updated.timetable.semester_id == backup_state.semester.id
    assert updated.semester.holidays == [date(2026, 9, 8)]
    assert updated.semester.end_date == date(2026, 12, 20)
    assert updated.snapshot == backup_state.snapshot
    assert updated.leave_plans == backup_state.leave_plans
    assert updated.rule_pack == backup_state.rule_pack
    assert updated.records == [backup_state.records[0]]
    assert result.dropped_records == 2
    updated.snapshot.buckets[0].attended_periods = 0
    updated.leave_plans.clear()
    assert export_backup(backup_state) == before


def test_apply_drops_record_when_slot_is_reassigned(backup_state: BackupState) -> None:
    data = json.loads(export_timetable(backup_state))
    data["slots"][0]["subject_id"] = "lab"

    result = apply_timetable(backup_state, json.dumps(data).encode())

    assert result.state.timetable.slots[0].subject_id == "lab"
    assert result.state.records == [backup_state.records[1]]
    assert result.dropped_records == 2


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("schema_version", 2, "Unsupported schema_version"),
        ("kind", "chhutti-backup", "Invalid kind"),
        ("subjects", [], "unknown subject"),
        ("start_date", "2027-01-01", "semester dates"),
        ("records", [], "records: Extra inputs"),
    ],
)
def test_invalid_share_cannot_preview_or_apply(
    backup_state: BackupState, field: str, value: object, message: str
) -> None:
    before = export_backup(backup_state)
    wire = json.loads(export_timetable(backup_state))
    wire[field] = value
    data = json.dumps(wire).encode()

    with pytest.raises(ValueError, match=message):
        preview_timetable(data)
    with pytest.raises(ValueError, match=message):
        apply_timetable(backup_state, data)
    assert export_backup(backup_state) == before
