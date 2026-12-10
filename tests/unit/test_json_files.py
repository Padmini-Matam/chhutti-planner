"""Personal backup format and all-or-nothing validation."""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from chhutti.adapters._json import MAX_JSON_BYTES
from chhutti.adapters.json_files import BackupState, export_backup, import_backup
from chhutti.engine.ledger import build_ledger
from chhutti.engine.schedule import expand_schedule


def test_backup_round_trip(backup_state: BackupState) -> None:
    data = export_backup(backup_state)
    wire = json.loads(data)
    restored = import_backup(data)

    assert restored == backup_state
    assert wire["schema_version"] == 1
    assert wire["kind"] == "chhutti-backup"
    assert wire["exported_at"] == "2026-09-20T12:30:15.123456Z"
    assert wire["semester"]["start_date"] == backup_state.semester.start_date.isoformat()
    assert wire["rule_pack"]["thresholds"]["aggregate_pct"] == "72.5"
    assert restored.rule_pack.thresholds.aggregate_pct == Decimal("72.5")
    assert wire["leave_plans"][0]["safety_buffer_pp"] == "2.250"


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b" " * (MAX_JSON_BYTES + 1), "256 KB size limit"),
        (b"{", "Invalid JSON"),
        (b"\xff", "Invalid JSON"),
        (b"[]", "expected an object"),
        (b'{"kind":"chhutti-timetable","schema_version":1}', "kind"),
        (b'{"kind":"chhutti-backup","schema_version":2}', "Unsupported schema_version"),
        (b'{"kind":"chhutti-backup","schema_version":true}', "Unsupported schema_version"),
        (b'{"kind":"wrong","kind":"chhutti-backup"}', "duplicate object field"),
    ],
)
def test_invalid_backup_upload_keeps_current_state(
    backup_state: BackupState, data: bytes, message: str
) -> None:
    current = backup_state
    before = current.model_copy(deep=True)
    with pytest.raises(ValueError, match=message):
        current = import_backup(data)
    assert current == before


def test_invalid_nested_model_keeps_current_state(backup_state: BackupState) -> None:
    current = backup_state
    data = json.loads(export_backup(current))
    data["snapshot"]["buckets"][0]["attended_periods"] = 41

    with pytest.raises(
        ValueError, match=r"snapshot\.buckets\.0:.*attended periods exceed counted periods"
    ):
        current = import_backup(json.dumps(data).encode())

    assert current is backup_state
    assert current.snapshot.buckets[0].attended_periods == 29


def test_backup_rejects_json_float_for_decimal(backup_state: BackupState) -> None:
    data = export_backup(backup_state).replace(b'"72.5"', b"72.5")
    with pytest.raises(ValueError, match=r"rule_pack\.thresholds\.aggregate_pct"):
        import_backup(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("occurrence_id", "unknown@2026-09-13"),
        ("date", "2026-09-14"),
        ("subject_id", "theory"),
    ],
)
def test_backup_rejects_present_record_that_does_not_match_schedule(
    backup_state: BackupState, field: str, value: str
) -> None:
    wire = json.loads(export_backup(backup_state))
    assert wire["records"][2]["status"] == "present"
    wire["records"][2][field] = value

    with pytest.raises(ValueError, match=r"records\.2 does not match the schedule"):
        import_backup(json.dumps(wire).encode())


@pytest.mark.parametrize(("field", "value"), [("date", "2026-09-14"), ("subject_id", "lab")])
def test_backup_rejects_mismatched_cancellation_for_a_scheduled_occurrence(
    backup_state: BackupState, field: str, value: str
) -> None:
    wire = json.loads(export_backup(backup_state))
    cancellation = wire["records"][0]
    assert cancellation["status"] == "cancelled"
    cancellation[field] = value

    with pytest.raises(ValueError, match=r"records\.0 .*date or subject"):
        import_backup(json.dumps(wire).encode())


@pytest.mark.parametrize(
    ("occurrence_id", "day"),
    [
        ("monday-theory@2026-09-14", "2026-09-14"),
        ("monday-theory@2026-09-21", "2026-09-21"),  # Holiday
        ("removed-slot@2026-09-07", "2026-09-07"),
        ("missing-occurrence", "2026-09-07"),
    ],
)
def test_backup_with_accepted_cancellation_builds_a_ledger(
    backup_state: BackupState, occurrence_id: str, day: str
) -> None:
    wire = json.loads(export_backup(backup_state))
    cancellation = wire["records"][0]
    cancellation.update(occurrence_id=occurrence_id, date=day)

    restored = import_backup(json.dumps(wire).encode())

    assert restored.records[0].model_dump(mode="json") == cancellation
    semester = restored.semester
    schedule = expand_schedule(
        semester,
        restored.timetable,
        restored.rule_pack,
        semester.start_date,
        semester.exam_cutoff_date,
    )
    ledger = build_ledger(
        restored.snapshot, restored.records, schedule, restored.rule_pack, semester.exam_cutoff_date
    )
    assert ledger.buckets[0].record_attended_periods == 3
    assert ledger.buckets[0].record_counted_periods == 6


def test_backup_size_limit(backup_state: BackupState) -> None:
    state = backup_state.model_copy(deep=True)
    state.snapshot.source = ""
    room = MAX_JSON_BYTES - len(export_backup(state))
    state.snapshot.source = "x" * (room - 2) + "é"
    data = export_backup(state)

    assert len(data) == MAX_JSON_BYTES
    assert import_backup(data) == state
    state.snapshot.source += "x"
    with pytest.raises(ValueError, match="chhutti-backup file exceeds the .* size limit"):
        export_backup(state)
    with pytest.raises(ValueError, match="chhutti-backup file exceeds the .* size limit"):
        import_backup(data + b" ")


def test_backup_timestamp_with_seconds_in_offset_preserves_instant(
    backup_state: BackupState,
) -> None:
    timestamp = datetime.fromisoformat("2026-09-20T17:51:25.123456+05:21:10")
    state = backup_state.model_copy(update={"exported_at": timestamp})

    data = export_backup(state)

    assert json.loads(data)["exported_at"] == "2026-09-20T12:30:15.123456Z"
    assert import_backup(data).exported_at == timestamp.astimezone(UTC)
    assert state.exported_at is timestamp
