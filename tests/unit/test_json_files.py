"""Personal backup format and all-or-nothing validation."""

import json
from decimal import Decimal

import pytest

from chhutti.adapters.json_files import BackupState, export_backup, import_backup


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
        (b" " * (256 * 1024 + 1), "256 KB size limit"),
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
