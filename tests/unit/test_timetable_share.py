"""Privacy, preview validation, and safe timetable replacement."""

import json
from datetime import date
from decimal import Decimal

import pytest

from chhutti.adapters._json import MAX_JSON_BYTES
from chhutti.adapters.json_files import BackupState, export_backup
from chhutti.adapters.timetable_share import apply_timetable, export_timetable, preview_timetable
from chhutti.engine.calculate import calculate_dashboard
from chhutti.engine.ledger import build_ledger
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, LeavePlan, Thresholds
from chhutti.engine.schedule import expand_schedule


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
    assert preview_timetable(data, backup_state).warning is None
    assert export_backup(backup_state) == before


def test_timetable_size_limit(backup_state: BackupState) -> None:
    room = MAX_JSON_BYTES - len(export_timetable(backup_state, class_label=""))
    label = "x" * (room - 2) + "é"
    data = export_timetable(backup_state, class_label=label)

    assert len(data) == MAX_JSON_BYTES
    assert preview_timetable(data).class_label == label
    apply_timetable(backup_state, data)
    with pytest.raises(ValueError, match="chhutti-timetable file exceeds the .* size limit"):
        export_timetable(backup_state, class_label=label + "x")
    with pytest.raises(ValueError, match="chhutti-timetable file exceeds the .* size limit"):
        preview_timetable(data + b" ")
    with pytest.raises(ValueError, match="chhutti-timetable file exceeds the .* size limit"):
        apply_timetable(backup_state, data + b" ")


def test_apply_drops_all_records_for_a_different_timetable_id(
    backup_state: BackupState,
) -> None:
    before = export_backup(backup_state)
    data = json.loads(export_timetable(backup_state))
    data["timetable_id"] = "replacement-timetable"
    data["revision"] = 5
    data["holidays"] = ["2026-09-08"]

    result = apply_timetable(backup_state, json.dumps(data).encode())
    updated = result.state

    assert updated.timetable.id == "replacement-timetable"
    assert updated.timetable.revision == 5
    assert updated.timetable.slots == backup_state.timetable.slots
    assert updated.timetable.extra_sessions == []
    assert updated.timetable.semester_id == backup_state.semester.id
    assert updated.semester.holidays == [date(2026, 9, 8)]
    assert updated.snapshot == backup_state.snapshot
    assert updated.leave_plans == backup_state.leave_plans
    assert updated.rule_pack == backup_state.rule_pack
    assert updated.records == []
    assert result.dropped_records == 3
    assert not result.attendance_reset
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


def test_apply_drops_morning_cancellation_when_slot_moves_to_afternoon(
    backup_state: BackupState,
) -> None:
    data = json.loads(export_timetable(backup_state))
    data["slots"][0].update(start_time="14:00:00", end_time="15:00:00")

    result = apply_timetable(backup_state, json.dumps(data).encode())

    assert result.state.records == [backup_state.records[1]]
    assert result.dropped_records == 2
    assert backup_state.records[0].status == "cancelled"
    assert backup_state.records[0].note == "Synthetic personal cancellation note"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("semester_id", "another-semester"),
        ("start_date", "2026-09-06"),
        ("end_date", "2026-12-20"),
        ("exam_cutoff_date", "2026-12-16"),
    ],
)
def test_each_semester_identity_change_requires_reset(
    backup_state: BackupState, field: str, value: str
) -> None:
    if field == "semester_id":
        data = export_timetable(backup_state, semester_id=value)
    else:
        wire = json.loads(export_timetable(backup_state))
        wire[field] = value
        data = json.dumps(wire).encode()

    assert preview_timetable(data, backup_state).warning == "New semester: attendance will be reset"
    with pytest.raises(ValueError, match="reset_attendance=True"):
        apply_timetable(backup_state, data)
    result = apply_timetable(backup_state, data, reset_attendance=True)
    assert result.attendance_reset
    assert getattr(result.state.semester, "id" if field == "semester_id" else field) == (
        value if field == "semester_id" else date.fromisoformat(value)
    )
    assert result.state.timetable.semester_id == result.state.semester.id


def test_january_timetable_requires_reset_and_dashboard_is_unknown(
    backup_state: BackupState,
) -> None:
    state = backup_state.model_copy(deep=True)
    january_leave = LeavePlan(
        id="january-leave",
        start_date=date(2027, 1, 5),
        end_date=date(2027, 1, 6),
        leave_type="personal",
    )
    state.leave_plans.append(january_leave)
    before = export_backup(state)
    wire = json.loads(export_timetable(state))
    wire.update(start_date="2027-01-04", end_date="2027-05-28", exam_cutoff_date="2027-05-21")
    data = json.dumps(wire).encode()

    assert _dashboard_status(state, date(2026, 9, 7)) == "compliant"
    with pytest.raises(ValueError, match="New semester: attendance will be reset"):
        apply_timetable(state, data)
    assert export_backup(state) == before

    result = apply_timetable(state, data, reset_attendance=True)
    updated = result.state
    assert result.attendance_reset
    assert result.dropped_records == 3
    assert result.dropped_leave_plans == 1
    assert updated.snapshot.quality == "unknown"
    assert updated.snapshot.buckets == [AttendanceBucket()]
    assert updated.snapshot.od_days_used is None
    assert updated.records == []
    assert updated.leave_plans == [january_leave]
    assert _dashboard_status(updated, date(2027, 1, 5)) == "unknown"
    assert export_backup(state) == before


@pytest.mark.parametrize("keep_theory_history", [True, False])
def test_removed_lab_bucket_is_reported_and_dashboard_uses_remaining_subject(
    backup_state: BackupState, keep_theory_history: bool
) -> None:
    state = backup_state.model_copy(deep=True)
    state.rule_pack.scope = "per_subject"
    state.rule_pack.thresholds = Thresholds(theory_pct=Decimal(75), lab_pct=Decimal(75))
    buckets = [AttendanceBucket(subject_id="lab", attended_periods=1, counted_periods=4)]
    if keep_theory_history:
        buckets.append(AttendanceBucket(subject_id="theory", attended_periods=3, counted_periods=4))
    state.snapshot = AttendanceSnapshot(
        as_of=state.snapshot.as_of,
        scope="per_subject",
        buckets=buckets,
        quality="exact",
        source="test",
    )
    wire = json.loads(export_timetable(state))
    wire["subjects"].pop()
    wire["slots"].pop()

    result = apply_timetable(state, json.dumps(wire).encode())

    assert result.dropped_snapshot_subject_ids == ("lab",)
    assert [bucket.subject_id for bucket in result.state.snapshot.buckets] == ["theory"]
    assert _dashboard_status(result.state, result.state.snapshot.as_of) == (
        "compliant" if keep_theory_history else "unknown"
    )
    # The replacement keeps theory history but the later theory class is unrecorded.
    assert _dashboard_status(result.state, date(2026, 9, 14)) == (
        "conditional" if keep_theory_history else "unknown"
    )


def _dashboard_status(state: BackupState, evaluation_date: date) -> str:
    schedule = expand_schedule(
        state.semester,
        state.timetable,
        state.rule_pack,
        state.semester.start_date,
        state.semester.exam_cutoff_date,
    )
    ledger = build_ledger(
        state.snapshot,
        state.records,
        schedule,
        state.rule_pack,
        evaluation_date,
        subject_ids=[subject.id for subject in state.timetable.subjects],
    )
    return calculate_dashboard(
        ledger, state.rule_pack, subjects=state.timetable.subjects
    ).overall_status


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
