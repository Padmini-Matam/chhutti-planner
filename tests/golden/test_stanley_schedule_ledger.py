"""Hand-calculated schedule and ledger for a synthetic Stanley semester."""

from datetime import date, time
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.calculate import calculate_dashboard
from chhutti.engine.ledger import build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    Semester,
    Slot,
    Subject,
    Timetable,
)
from chhutti.engine.schedule import expand_schedule


def test_stanley_holiday_cancellation_and_three_period_lab() -> None:
    rules = load_rule_pack(Path(__file__).resolve().parents[2] / "rule_packs/stanley-ou-2023.yaml")
    semester = Semester(
        id="dec",
        label="December 2026",
        start_date=date(2026, 12, 14),
        end_date=date(2026, 12, 31),
        exam_cutoff_date=date(2026, 12, 24),
        rule_pack_id=rules.id,
        rule_pack_version=rules.version,
        holidays=[date(2026, 12, 16)],
    )
    timetable = Timetable(
        schema_version=1,
        id="timetable",
        revision=1,
        semester_id=semester.id,
        subjects=[
            Subject(id="maths", name="Maths", kind="theory"),
            Subject(id="dbms", name="DBMS Lab", kind="lab"),
        ],
        slots=[
            Slot(
                id="maths-mon",
                subject_id="maths",
                weekday=0,
                start_time=time(9),
                end_time=time(10),
                periods=1,
            ),
            Slot(
                id="maths-wed",
                subject_id="maths",
                weekday=2,
                start_time=time(9),
                end_time=time(10),
                periods=1,
            ),
            Slot(
                id="maths-fri",
                subject_id="maths",
                weekday=4,
                start_time=time(9),
                end_time=time(10),
                periods=1,
            ),
            Slot(
                id="dbms-tue",
                subject_id="dbms",
                weekday=1,
                start_time=time(9),
                end_time=time(12),
                periods=3,
            ),
        ],
    )
    opening = AttendanceSnapshot(
        as_of=date(2026, 12, 13),
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=60, counted_periods=80)],
    )

    schedule = expand_schedule(
        semester,
        timetable,
        rules,
        semester.start_date,
        semester.end_date,
        cancelled_occurrence_ids={"maths-mon@2026-12-21"},
    )
    assert [(item.occurrence_id, item.weight) for item in schedule] == [
        ("maths-mon@2026-12-14", 1),
        ("dbms-tue@2026-12-15", 3),
        ("maths-fri@2026-12-18", 1),
        ("dbms-tue@2026-12-22", 3),
        ("maths-wed@2026-12-23", 1),
    ]
    records = [
        AttendanceRecord(
            occurrence_id="maths-mon@2026-12-14",
            date=date(2026, 12, 14),
            subject_id="maths",
            status="present",
        ),
        AttendanceRecord(
            occurrence_id="dbms-tue@2026-12-15",
            date=date(2026, 12, 15),
            subject_id="dbms",
            status="absent",
        ),
        AttendanceRecord(
            occurrence_id="maths-fri@2026-12-18",
            date=date(2026, 12, 18),
            subject_id="maths",
            status="present",
        ),
        AttendanceRecord(
            occurrence_id="maths-mon@2026-12-21",
            date=date(2026, 12, 21),
            subject_id="maths",
            status="cancelled",
        ),
        AttendanceRecord(
            occurrence_id="dbms-tue@2026-12-22",
            date=date(2026, 12, 22),
            subject_id="dbms",
            status="present",
        ),
        AttendanceRecord(
            occurrence_id="maths-wed@2026-12-23",
            date=date(2026, 12, 23),
            subject_id="maths",
            status="present",
        ),
    ]
    ledger = build_ledger(opening, records, schedule, rules, semester.end_date)
    (bucket,) = ledger.buckets
    # Three present theory periods and one present lab add 6 to both totals.
    # The absent lab adds 3 to counted only. The holiday and cancellation contribute 0.
    assert ledger.quality == bucket.quality == "exact"
    assert (bucket.attended_periods, bucket.counted_periods) == (66, 89)
    assert bucket.attended_periods is not None and bucket.counted_periods is not None
    assert rules.thresholds.aggregate_pct == Decimal(75)
    assert Fraction(100 * bucket.attended_periods, bucket.counted_periods) < Fraction(75)
    assert round(Decimal(100 * bucket.attended_periods) / bucket.counted_periods, 2) == Decimal(
        "74.16"
    )
    result = calculate_dashboard(ledger, rules)
    (attendance,) = result.buckets
    assert attendance.display_pct == Decimal("74.16")
    assert result.overall_status == attendance.status == "conditional"
    assert result.conditional_fee_inr == attendance.conditional_fee_inr == 2000
    assert attendance.margin_periods == Decimal("-0.75")
    assert attendance.safe_skip_periods == 0
