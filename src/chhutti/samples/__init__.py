"""Synthetic data for exploring Chhutti."""

from datetime import UTC, date, datetime, time, timedelta

from chhutti.adapters.json_files import BackupState
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    RulePack,
    Semester,
    Slot,
    Subject,
    Timetable,
)


def stanley_sample(rule: RulePack, today: date) -> BackupState:
    """Build a made-up Stanley semester with classes still ahead of the demo date."""
    return _sample(
        rule,
        today,
        "sample-stanley",
        "Made-up Stanley semester",
        [AttendanceBucket(attended_periods=23, counted_periods=30)],
    )


def per_subject_sample(rule: RulePack, today: date) -> BackupState:
    """Build an example where 40 of 50 classes were attended but a lab falls short."""
    return _sample(
        rule,
        today,
        "sample-per-subject",
        "Made-up per-subject college",
        [
            AttendanceBucket(subject_id="maths", attended_periods=17, counted_periods=20),
            AttendanceBucket(subject_id="programming", attended_periods=17, counted_periods=20),
            AttendanceBucket(subject_id="programming-lab", attended_periods=6, counted_periods=10),
        ],
    )


def _sample(
    rule: RulePack,
    today: date,
    semester_id: str,
    label: str,
    buckets: list[AttendanceBucket],
) -> BackupState:
    holidays = sorted({today + timedelta(days=12), date(2026, 12, 25), date(2027, 1, 1)})
    semester = Semester(
        id=semester_id,
        label=label,
        start_date=min(today - timedelta(weeks=6), holidays[0]),
        end_date=max(today + timedelta(weeks=8), holidays[-1]),
        exam_cutoff_date=today + timedelta(weeks=7),
        rule_pack_id=rule.id,
        rule_pack_version=rule.version,
        holidays=holidays,
    )
    return BackupState(
        exported_at=datetime.combine(today, time(), tzinfo=UTC),
        semester=semester,
        rule_pack=rule,
        timetable=Timetable(
            schema_version=1,
            id="sample-weekly-classes",
            revision=1,
            semester_id=semester.id,
            subjects=[
                Subject(id="maths", name="Engineering Maths", kind="theory"),
                Subject(id="programming", name="Programming", kind="theory"),
                Subject(id="programming-lab", name="Programming Lab", kind="lab"),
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
                    id="programming-tue",
                    subject_id="programming",
                    weekday=1,
                    start_time=time(10),
                    end_time=time(11),
                    periods=1,
                ),
                Slot(
                    id="lab-thu",
                    subject_id="programming-lab",
                    weekday=3,
                    start_time=time(13),
                    end_time=time(16),
                    periods=3,
                ),
            ],
        ),
        snapshot=AttendanceSnapshot(
            as_of=today - timedelta(days=1),
            scope=rule.scope,
            buckets=buckets,
            quality="exact",
            source="Made-up sample figures",
        ),
    )
