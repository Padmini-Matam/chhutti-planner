"""Shared synthetic fixtures for testing the JSON adapters."""

from datetime import UTC, date, datetime, time
from decimal import Decimal

import pytest
from hypothesis import settings

from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    CondonationRules,
    CountingRules,
    CutoffRules,
    ExtraSession,
    LeavePlan,
    ODRules,
    RoundingRules,
    RulePack,
    Semester,
    Slot,
    Subject,
    Thresholds,
    Timetable,
)

settings.register_profile("nightly", max_examples=500, deadline=None)


@pytest.fixture(scope="session")
def backup_state() -> BackupState:
    """Provide a complete test backup with synthetic personal data."""
    monday = date(2026, 9, 7)
    tuesday = date(2026, 9, 8)
    sunday = date(2026, 9, 13)
    return BackupState(
        exported_at=datetime(2026, 9, 20, 12, 30, 15, 123456, tzinfo=UTC),
        semester=Semester(
            id="private-semester-id",
            label="Private semester label",
            start_date=monday,
            end_date=date(2026, 12, 18),
            exam_cutoff_date=date(2026, 12, 15),
            rule_pack_id="synthetic-policy",
            rule_pack_version=1,
            holidays=[date(2026, 9, 21)],
        ),
        rule_pack=RulePack(
            schema_version=1,
            id="synthetic-policy",
            version=1,
            label="Synthetic test rule",
            status="custom",
            sources=[],
            scope="aggregate",
            thresholds=Thresholds(aggregate_pct=Decimal("72.5")),
            counting=CountingRules(mode="periods", default_theory_periods=1, default_lab_periods=3),
            rounding=RoundingRules(eligibility="exact", digits=2, display_digits=2),
            condonation=CondonationRules(enabled=False),
            od=ODRules(enabled=False),
            cutoff=CutoffRules(),
        ),
        timetable=Timetable(
            schema_version=1,
            id="synthetic-timetable",
            revision=2,
            semester_id="private-semester-id",
            subjects=[
                Subject(id="theory", name="Theory", kind="theory"),
                Subject(id="lab", name="Lab", kind="lab"),
            ],
            slots=[
                Slot(
                    id="monday-theory",
                    subject_id="theory",
                    weekday=0,
                    start_time=time(9),
                    end_time=time(10),
                    periods=1,
                ),
                Slot(
                    id="tuesday-lab",
                    subject_id="lab",
                    weekday=1,
                    start_time=time(10),
                    end_time=time(13),
                    periods=3,
                ),
            ],
            extra_sessions=[
                ExtraSession(
                    id="private-makeup",
                    subject_id="lab",
                    date=sunday,
                    start_time=time(9),
                    periods=3,
                )
            ],
        ),
        snapshot=AttendanceSnapshot(
            as_of=monday,
            scope="aggregate",
            buckets=[AttendanceBucket(attended_periods=29, counted_periods=40)],
            quality="exact",
            source="Private snapshot source",
        ),
        records=[
            AttendanceRecord(
                occurrence_id=f"monday-theory@{monday}",
                date=monday,
                subject_id="theory",
                status="cancelled",
                note="Synthetic personal cancellation note",
            ),
            AttendanceRecord(
                occurrence_id=f"tuesday-lab@{tuesday}",
                date=tuesday,
                subject_id="lab",
                status="od",
                approved=True,
            ),
            AttendanceRecord(
                occurrence_id=f"private-makeup@{sunday}",
                date=sunday,
                subject_id="lab",
                status="present",
            ),
        ],
        leave_plans=[
            LeavePlan(
                id="private-leave-plan",
                start_date=date(2026, 10, 1),
                end_date=date(2026, 10, 2),
                leave_type="medical",
                approved=True,
                safety_buffer_pp=Decimal("2.250"),
            )
        ],
    )
