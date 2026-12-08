"""Contract validation tests using synthetic student data."""

from datetime import date, time
from decimal import Decimal

import pytest
from pydantic import ValidationError

from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    LeavePlan,
    PeriodRange,
    RulePack,
    Semester,
    Slot,
    Subject,
    Timetable,
)


def semester_data() -> dict[str, object]:
    """Return a valid synthetic semester."""
    return {
        "id": "s1",
        "label": "Example",
        "start_date": date(2026, 8, 1),
        "end_date": date(2026, 12, 31),
        "exam_cutoff_date": date(2026, 12, 20),
        "rule_pack_id": "example",
        "rule_pack_version": 1,
    }


def timetable_data() -> dict[str, object]:
    """Return a valid synthetic timetable."""
    return {
        "schema_version": 1,
        "id": "t1",
        "revision": 1,
        "semester_id": "s1",
        "subjects": [Subject(id="math", name="Math", kind="theory")],
        "slots": [
            Slot(
                id="a",
                subject_id="math",
                weekday=0,
                start_time=time(9),
                end_time=time(10),
                periods=1,
            )
        ],
    }


def rule_data() -> dict[str, object]:
    """Return a valid illustrative rule pack."""
    return {
        "schema_version": 1,
        "id": "example",
        "version": 1,
        "label": "Example",
        "status": "illustrative",
        "sources": [{"kind": "assumption", "note": "Synthetic test policy"}],
        "scope": "aggregate",
        "thresholds": {"aggregate_pct": Decimal("75")},
        "counting": {
            "mode": "periods",
            "default_theory_periods": 1,
            "default_lab_periods": 3,
        },
        "rounding": {"eligibility": "exact", "digits": 0, "display_digits": 2},
        "condonation": {"enabled": False},
        "od": {"enabled": False},
        "cutoff": {},
    }


def test_valid_contracts() -> None:
    """Accept valid semester, timetable, rule, snapshot and plan contracts."""
    assert Semester(**semester_data()).id == "s1"
    assert Timetable(**timetable_data()).slots[0].periods == 1
    assert RulePack(**rule_data()).thresholds.aggregate_pct == Decimal("75")
    snapshot = AttendanceSnapshot(
        as_of=date(2026, 12, 1),
        scope="aggregate",
        buckets=[AttendanceBucket(attended_periods=30, counted_periods=40)],
        quality="exact",
        source="class in-charge",
    )
    assert snapshot.buckets[0].attended_periods == 30
    assert (
        LeavePlan(
            id="leave",
            start_date=date(2026, 12, 2),
            end_date=date(2026, 12, 3),
            leave_type="personal",
            horizon_date=date(2026, 12, 20),
        ).approved
        is False
    )


def test_unknown_fields_forbidden() -> None:
    """Reject extra fields instead of silently ignoring misspellings."""
    with pytest.raises(ValidationError, match="extra_forbidden"):
        Semester(**semester_data(), surprise=True)


@pytest.mark.parametrize(
    ("start", "cutoff", "end"),
    [
        (date(2026, 12, 2), date(2026, 12, 1), date(2026, 12, 3)),
        (date(2026, 12, 1), date(2026, 12, 4), date(2026, 12, 3)),
    ],
)
def test_semester_date_order(start: date, cutoff: date, end: date) -> None:
    """Reject cutoffs outside the semester."""
    data = semester_data() | {
        "start_date": start,
        "exam_cutoff_date": cutoff,
        "end_date": end,
    }
    with pytest.raises(ValidationError, match="start <= cutoff <= end"):
        Semester(**data)


def test_attended_cannot_exceed_counted() -> None:
    """Reject an impossible exact opening balance."""
    with pytest.raises(ValidationError, match="attended periods exceed counted periods"):
        AttendanceBucket(attended_periods=11, counted_periods=10)


@pytest.mark.parametrize("value", [-1, -2])
def test_negative_periods_rejected(value: int) -> None:
    """Reject negative counted and weighted periods."""
    with pytest.raises(ValidationError):
        AttendanceBucket(attended_periods=0, counted_periods=value)
    with pytest.raises(ValidationError):
        Slot(
            id="x",
            subject_id="math",
            weekday=0,
            start_time=time(9),
            end_time=time(10),
            periods=value,
        )


def test_duplicate_ids_rejected() -> None:
    """Reject duplicate subject and slot IDs."""
    data = timetable_data()
    data["subjects"] = data["subjects"] * 2
    with pytest.raises(ValidationError, match="duplicate subject IDs"):
        Timetable(**data)
    data = timetable_data()
    data["slots"] = data["slots"] * 2
    with pytest.raises(ValidationError, match="duplicate class IDs"):
        Timetable(**data)


def test_unknown_subject_rejected() -> None:
    """Require each class to refer to a defined subject."""
    data = timetable_data()
    data["slots"] = [data["slots"][0].model_copy(update={"subject_id": "missing"})]
    with pytest.raises(ValidationError, match="unknown subject"):
        Timetable(**data)


def test_overlapping_weekday_slots_rejected() -> None:
    """Reject overlapping slots even for different subjects."""
    data = timetable_data()
    data["slots"] = [
        *data["slots"],
        Slot(
            id="b",
            subject_id="math",
            weekday=0,
            start_time=time(9, 30),
            end_time=time(10, 30),
            periods=1,
        ),
    ]
    with pytest.raises(ValidationError, match="overlapping slots"):
        Timetable(**data)


def test_per_subject_rule_requires_both_thresholds() -> None:
    """Require theory and lab thresholds for subject evaluation."""
    data = rule_data() | {"scope": "per_subject"}
    with pytest.raises(ValidationError, match="requires theory_pct and lab_pct"):
        RulePack(**data)


def test_estimate_requires_feasible_ranges() -> None:
    """Reject estimates with no feasible attendance pair."""
    with pytest.raises(ValidationError, match="no feasible pair"):
        AttendanceBucket(
            attended_range=PeriodRange(minimum=20, maximum=25),
            counted_range=PeriodRange(minimum=10, maximum=19),
        )
