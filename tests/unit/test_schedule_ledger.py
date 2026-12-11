"""Boundary and policy tests for dated classes and attendance records."""

from datetime import date, time
from fractions import Fraction

import pytest

from chhutti.engine.ledger import build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    ExtraSession,
    PeriodRange,
    RulePack,
    Semester,
    Slot,
    Subject,
    Timetable,
)
from chhutti.engine.rules import build_custom_rule_pack
from chhutti.engine.schedule import Occurrence, ScheduledClassList, expand_schedule


@pytest.fixture
def rules() -> RulePack:
    return build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=5, od_enabled=True)


@pytest.fixture
def semester() -> Semester:
    return Semester(
        id="dec",
        label="December",
        start_date=date(2026, 12, 14),
        end_date=date(2026, 12, 31),
        exam_cutoff_date=date(2026, 12, 21),
        rule_pack_id="custom",
        rule_pack_version=1,
        holidays=[date(2026, 12, 16), date(2026, 12, 20)],
    )


@pytest.fixture
def timetable() -> Timetable:
    return Timetable(
        schema_version=1,
        id="table",
        revision=1,
        semester_id="dec",
        subjects=[Subject(id="lab", name="Lab", kind="lab")],
        slots=[
            Slot(
                id="mon",
                subject_id="lab",
                weekday=0,
                start_time=time(9),
                end_time=time(12),
                periods=3,
            ),
            Slot(
                id="wed",
                subject_id="lab",
                weekday=2,
                start_time=time(9),
                end_time=time(12),
                periods=3,
            ),
            Slot(
                id="sun",
                subject_id="lab",
                weekday=6,
                start_time=time(9),
                end_time=time(12),
                periods=3,
            ),
        ],
        extra_sessions=[
            ExtraSession(
                id="makeup",
                subject_id="lab",
                date=date(2026, 12, 20),
                start_time=time(9),
                periods=2,
            ),
            ExtraSession(
                id="early", subject_id="lab", date=date(2026, 12, 13), start_time=time(9), periods=3
            ),
            ExtraSession(
                id="late", subject_id="lab", date=date(2026, 12, 22), start_time=time(9), periods=3
            ),
        ],
    )


@pytest.mark.parametrize("mode", ["periods", "sessions"])
def test_holiday_sunday_extra_and_semester_bounds(
    semester: Semester, timetable: Timetable, rules: RulePack, mode: str
) -> None:
    rules = rules.model_copy(update={"counting": rules.counting.model_copy(update={"mode": mode})})
    schedule = expand_schedule(semester, timetable, rules, date(2026, 12, 1), date(2027, 1, 1))
    assert schedule == (
        Occurrence(
            "mon@2026-12-14",
            date(2026, 12, 14),
            "lab",
            "lab",
            3 if mode == "periods" else 1,
            "weekly",
            periods=3,
        ),
        Occurrence(
            "makeup@2026-12-20",
            date(2026, 12, 20),
            "lab",
            "lab",
            2 if mode == "periods" else 1,
            "extra",
            periods=2,
        ),
        Occurrence(
            "mon@2026-12-21",
            date(2026, 12, 21),
            "lab",
            "lab",
            3 if mode == "periods" else 1,
            "weekly",
            periods=3,
        ),
    )
    assert ScheduledClassList(schedule).period_count == 8


def test_schedule_accepts_a_single_day_window(
    semester: Semester, timetable: Timetable, rules: RulePack
) -> None:
    day = date(2026, 12, 20)
    (occurrence,) = expand_schedule(semester, timetable, rules, day, day)
    assert occurrence.occurrence_id == "makeup@2026-12-20"
    after = date(2026, 12, 22)
    assert expand_schedule(semester, timetable, rules, after, after) == ()


def test_schedule_removes_cancelled_weekly_and_extra_sessions(
    semester: Semester, timetable: Timetable, rules: RulePack
) -> None:
    schedule = expand_schedule(
        semester,
        timetable,
        rules,
        semester.start_date,
        semester.end_date,
        cancelled_occurrence_ids={"mon@2026-12-14", "makeup@2026-12-20"},
    )
    assert [item.occurrence_id for item in schedule] == ["mon@2026-12-21"]


def test_exclusive_exam_cutoff_omits_classes_on_the_cutoff_day(
    semester: Semester, timetable: Timetable, rules: RulePack
) -> None:
    rules = rules.model_copy(
        update={"cutoff": rules.cutoff.model_copy(update={"inclusive": False})}
    )
    schedule = expand_schedule(semester, timetable, rules, semester.start_date, semester.end_date)
    assert [item.occurrence_id for item in schedule] == ["mon@2026-12-14", "makeup@2026-12-20"]


@pytest.fixture
def snapshot() -> AttendanceSnapshot:
    return AttendanceSnapshot(
        as_of=date(2026, 12, 14),
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=8, counted_periods=10, excluded_od_periods=2)],
        od_days_used=1,
    )


def test_record_window_is_exclusive_at_snapshot_and_inclusive_at_evaluation(
    semester: Semester, timetable: Timetable, rules: RulePack, snapshot: AttendanceSnapshot
) -> None:
    snapshot = snapshot.model_copy(update={"as_of": date(2026, 12, 20)})
    schedule = expand_schedule(semester, timetable, rules, semester.start_date, semester.end_date)
    records = [
        AttendanceRecord(
            occurrence_id=item.occurrence_id,
            date=item.date,
            subject_id=item.subject_id,
            status="present",
        )
        for item in schedule
    ]
    (on_snapshot,) = build_ledger(snapshot, records, schedule, rules, snapshot.as_of).buckets
    (after_snapshot,) = build_ledger(snapshot, records, schedule, rules, date(2026, 12, 21)).buckets
    assert (on_snapshot.attended_periods, on_snapshot.counted_periods) == (8, 10)
    assert (after_snapshot.attended_periods, after_snapshot.counted_periods) == (11, 13)


def test_od_and_unknown_records(rules: RulePack, snapshot: AttendanceSnapshot) -> None:
    day = date(2026, 12, 15)
    records = [
        AttendanceRecord(
            occurrence_id="approved-lab", date=day, subject_id="lab", status="od", approved=True
        ),
        AttendanceRecord(
            occurrence_id="approved-theory",
            date=day,
            subject_id="theory",
            status="od",
            approved=True,
        ),
        AttendanceRecord(occurrence_id="unapproved", date=day, subject_id="lab", status="od"),
        AttendanceRecord(occurrence_id="unknown", date=day, subject_id="lab", status="unknown"),
        AttendanceRecord(occurrence_id="medical", date=day, subject_id="theory", status="medical"),
    ]
    schedule = [
        Occurrence("approved-lab", day, "lab", "lab", 3, "weekly"),
        Occurrence("approved-theory", day, "theory", "theory", 1, "weekly"),
        Occurrence("unapproved", day, "lab", "lab", 2, "weekly"),
        Occurrence("unknown", day, "lab", "lab", 5, "weekly"),
        Occurrence("medical", day, "theory", "theory", 1, "weekly"),
    ]
    ledger = build_ledger(snapshot, records, schedule, rules, day)
    (bucket,) = ledger.buckets
    assert bucket.attended_range == PeriodRange(minimum=8, maximum=13)
    assert bucket.counted_range == PeriodRange(minimum=13, maximum=18)
    assert bucket.excluded_od_periods == 6
    assert bucket.record_od_periods == 4
    assert ledger.approved_od_dates == {day}
    assert ledger.od_days_used == 2
    assert ledger.conditional_od_records == 1
    assert ledger.unknown_records == bucket.unknown_records == 1


def test_unrecorded_weighted_classes_match_explicit_unknown_records(
    rules: RulePack, snapshot: AttendanceSnapshot
) -> None:
    day = date(2026, 12, 15)
    lab = Occurrence("lab", day, "lab", "lab", 3, "weekly")
    other = Occurrence("other", day, "lab", "lab", 3, "weekly")
    schedule = [
        Occurrence("snapshot-day", snapshot.as_of, "lab", "lab", 3, "weekly"),
        lab,
        other,
        Occurrence("future", date(2026, 12, 16), "lab", "lab", 3, "weekly"),
    ]
    cancelled = AttendanceRecord(
        occurrence_id="other", date=day, subject_id="lab", status="cancelled"
    )
    unknown = AttendanceRecord(occurrence_id="lab", date=day, subject_id="lab", status="unknown")

    ledger = build_ledger(snapshot, [cancelled], schedule, rules, day)

    assert ledger == build_ledger(snapshot, [unknown, cancelled], schedule, rules, day)
    assert ledger.unresolved_occurrences == (lab,)
    (bucket,) = ledger.buckets
    assert bucket.worst_case_totals == (8, 13)
    assert bucket.best_case_totals == (11, 13)


@pytest.mark.parametrize("status", ["unknown", "od"])
def test_three_period_lab_with_unknown_attendance_or_disabled_od(
    snapshot: AttendanceSnapshot, status: str
) -> None:
    rules = build_custom_rule_pack(
        minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=False
    )
    snapshot = snapshot.model_copy(
        update={"buckets": [AttendanceBucket(attended_periods=75, counted_periods=100)]}
    )
    day = date(2026, 12, 15)
    occurrence = Occurrence("lab@2026-12-15", day, "lab", "lab", 3, "weekly")
    record = AttendanceRecord.model_validate(
        {
            "occurrence_id": occurrence.occurrence_id,
            "date": day,
            "subject_id": "lab",
            "status": status,
            "approved": status == "od",
        }
    )
    ledger = build_ledger(snapshot, [record], [occurrence], rules, day)
    (bucket,) = ledger.buckets
    assert bucket.worst_case_totals == (75, 103)
    assert bucket.worst_case == Fraction(75, 103)
    if status == "unknown":
        assert ledger.quality == bucket.quality == "estimate"
        assert bucket.attended_periods is bucket.counted_periods is None
        assert bucket.attended_range == PeriodRange(minimum=75, maximum=78)
        assert bucket.counted_range == PeriodRange(minimum=100, maximum=103)
        assert ledger.warnings == ()
    else:
        assert ledger.quality == bucket.quality == "exact"
        assert (bucket.attended_periods, bucket.counted_periods) == (75, 103)
        assert ledger.warnings == ("OD is not recognised by this rule pack.",)
        assert bucket.record_od_periods == ledger.conditional_od_records == 0
        assert ledger.approved_od_dates == frozenset()


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        ("duplicate", "duplicate attendance record"),
        ("unknown", "unknown occurrence ID"),
        ("date", "date or subject does not match"),
        ("subject", "date or subject does not match"),
    ],
)
def test_reject_invalid_records(
    snapshot: AttendanceSnapshot, rules: RulePack, failure: str, message: str
) -> None:
    day = date(2026, 12, 15)
    occurrence = Occurrence("lab@2026-12-15", day, "lab", "lab", 3, "weekly")
    record = AttendanceRecord(
        occurrence_id=occurrence.occurrence_id, date=day, subject_id="lab", status="present"
    )
    records = {
        "duplicate": [record, record],
        "unknown": [record.model_copy(update={"occurrence_id": "missing"})],
        "date": [record.model_copy(update={"date": date(2026, 12, 16)})],
        "subject": [record.model_copy(update={"subject_id": "wrong"})],
    }[failure]
    with pytest.raises(ValueError, match=message):
        build_ledger(snapshot, records, [occurrence], rules, day)


def test_aggregate_snapshot_cannot_supply_per_subject_history(snapshot: AttendanceSnapshot) -> None:
    rules = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    day = date(2026, 12, 15)
    occurrence = Occurrence("lab@2026-12-15", day, "lab", "lab", 3, "weekly")
    record = AttendanceRecord(
        occurrence_id=occurrence.occurrence_id, date=day, subject_id="lab", status="present"
    )
    ledger = build_ledger(snapshot, [record], [occurrence], rules, day, subject_ids=["maths"])
    lab, maths = ledger.buckets
    assert ledger.quality == "exact"
    assert (lab.subject_id, maths.subject_id) == ("lab", "maths")
    for bucket in (lab, maths):
        assert bucket.quality == "unknown"
        assert bucket.attended_periods is bucket.counted_periods is None
    assert (lab.record_attended_periods, lab.record_counted_periods) == (3, 3)
    assert (maths.record_attended_periods, maths.record_counted_periods) == (0, 0)


def test_subject_snapshots_are_kept_separate_or_summed_by_scope(rules: RulePack) -> None:
    day = date(2026, 12, 15)
    snapshot = AttendanceSnapshot(
        as_of=day,
        scope="per_subject",
        quality="exact",
        source="synthetic",
        buckets=[
            AttendanceBucket(subject_id="lab", attended_periods=2, counted_periods=5),
            AttendanceBucket(subject_id="maths", attended_periods=9, counted_periods=10),
        ],
    )
    (aggregate,) = build_ledger(snapshot, [], [], rules, day).buckets
    assert (aggregate.attended_periods, aggregate.counted_periods) == (11, 15)
    per_subject = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    assert [
        (bucket.subject_id, bucket.attended_periods, bucket.counted_periods)
        for bucket in build_ledger(snapshot, [], [], per_subject, day).buckets
    ] == [("lab", 2, 5), ("maths", 9, 10)]


def test_incomplete_subject_snapshot_does_not_supply_an_exact_aggregate(rules: RulePack) -> None:
    day = date(2026, 12, 15)
    snapshot = AttendanceSnapshot(
        as_of=day,
        scope="per_subject",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(subject_id="maths", attended_periods=9, counted_periods=10)],
    )
    (bucket,) = build_ledger(snapshot, [], [], rules, day, subject_ids=["maths", "lab"]).buckets
    assert bucket.quality == "unknown"
    assert bucket.attended_periods is bucket.counted_periods is None


def test_aggregate_of_subject_estimates_pairs_feasible_extremes(rules: RulePack) -> None:
    day = date(2026, 12, 15)
    snapshot = AttendanceSnapshot(
        as_of=day,
        scope="per_subject",
        quality="estimate",
        source="synthetic",
        buckets=[
            AttendanceBucket(
                subject_id="lab",
                attended_range=PeriodRange(minimum=0, maximum=80),
                counted_range=PeriodRange(minimum=0, maximum=100),
            ),
            AttendanceBucket(
                subject_id="maths",
                attended_range=PeriodRange(minimum=0, maximum=0),
                counted_range=PeriodRange(minimum=30, maximum=30),
            ),
        ],
    )
    (aggregate,) = build_ledger(snapshot, [], [], rules, day).buckets
    assert aggregate.quality == "estimate"
    assert aggregate.worst_case_totals == (0, 130)
    assert aggregate.best_case_totals == (80, 110)
    assert aggregate.worst_case == Fraction(0, 130)
    assert aggregate.attended_range is aggregate.counted_range is None
    assert aggregate.attended_periods is aggregate.counted_periods is None

    per_subject = build_custom_rule_pack(minimum_pct=75, scope="per_subject", lab_periods=3)
    lab, maths = build_ledger(snapshot, [], [], per_subject, day).buckets
    assert [(bucket.attended_range, bucket.counted_range) for bucket in (lab, maths)] == [
        (opening.attended_range, opening.counted_range) for opening in snapshot.buckets
    ]


def test_reject_evaluation_before_the_opening_snapshot(
    rules: RulePack, snapshot: AttendanceSnapshot
) -> None:
    with pytest.raises(ValueError, match="evaluation date precedes the snapshot"):
        build_ledger(snapshot, [], [], rules, date(2026, 12, 13))


@pytest.mark.parametrize("quality", ["estimate", "unknown"])
def test_snapshot_quality_and_estimate_ranges_survive_records(
    rules: RulePack, quality: str
) -> None:
    opening = AttendanceBucket()
    if quality == "estimate":
        opening = AttendanceBucket(
            attended_range=PeriodRange(minimum=6, maximum=8),
            counted_range=PeriodRange(minimum=9, maximum=12),
        )
    snapshot = AttendanceSnapshot.model_validate(
        {
            "as_of": date(2026, 12, 14),
            "scope": "aggregate",
            "quality": quality,
            "source": "synthetic",
            "buckets": [opening],
        }
    )
    day = date(2026, 12, 15)
    occurrence = Occurrence("lab@2026-12-15", day, "lab", "lab", 3, "weekly")
    record = AttendanceRecord(
        occurrence_id=occurrence.occurrence_id, date=day, subject_id="lab", status="present"
    )
    ledger = build_ledger(snapshot, [record], [occurrence], rules, day)
    (bucket,) = ledger.buckets
    assert ledger.quality == bucket.quality == quality
    assert bucket.attended_periods is bucket.counted_periods is None
    assert ledger.od_days_used is None
    if quality == "estimate":
        assert bucket.attended_range == PeriodRange(minimum=9, maximum=11)
        assert bucket.counted_range == PeriodRange(minimum=12, maximum=15)
        assert bucket.best_case_totals == (11, 12)
    else:
        assert bucket.attended_range is bucket.counted_range is None
