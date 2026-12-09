"""Generated checks for ledger arithmetic, record identity and cutoff behavior."""

from dataclasses import replace
from datetime import date, time, timedelta
from typing import NamedTuple

import pytest
from hypothesis import given
from hypothesis import strategies as st

from chhutti.engine.ledger import LedgerResult, build_ledger
from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    ExtraSession,
    Semester,
    Subject,
    Timetable,
)
from chhutti.engine.rules import build_custom_rule_pack
from chhutti.engine.schedule import Occurrence, expand_schedule

START = date(2026, 12, 14)
STATUSES = ("present", "absent", "medical", "od", "cancelled", "unknown")
RULES = build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=3, od_enabled=True)


class Case(NamedTuple):
    snapshot: AttendanceSnapshot
    records: list[AttendanceRecord]
    schedule: list[Occurrence]
    cutoff: date

    def ledger(self, records: list[AttendanceRecord]) -> LedgerResult:
        """Evaluate this opening history and schedule for the supplied record state."""
        return build_ledger(self.snapshot, records, self.schedule, RULES, self.cutoff)


@st.composite
def cases(draw: st.DrawFn) -> Case:
    """Generate histories and valid, distinct weighted records across several dates."""
    counted = draw(st.integers(0, 500))
    attended = draw(st.integers(0, counted))
    snapshot = AttendanceSnapshot(
        as_of=START - timedelta(days=1),
        scope="aggregate",
        quality="exact",
        source="synthetic",
        buckets=[AttendanceBucket(attended_periods=attended, counted_periods=counted)],
    )
    classes = draw(
        st.lists(
            st.tuples(st.integers(1, 6), st.sampled_from(STATUSES), st.booleans()),
            min_size=1,
            max_size=12,
        )
    )
    schedule = []
    records = []
    for index, (weight, status, approved) in enumerate(classes):
        day = START + timedelta(days=index // 2)
        occurrence_id = f"class-{index}@{day}"
        schedule.append(Occurrence(occurrence_id, day, "lab", "lab", weight, "extra"))
        records.append(
            AttendanceRecord.model_validate(
                {
                    "occurrence_id": occurrence_id,
                    "date": day,
                    "subject_id": "lab",
                    "status": status,
                    "approved": approved,
                }
            )
        )
    return Case(snapshot, records, schedule, schedule[-1].date)


@given(cases())
def test_attended_total_is_between_zero_and_counted(case: Case) -> None:
    (bucket,) = case.ledger(case.records).buckets
    assert bucket.attended_periods is not None and bucket.counted_periods is not None
    assert 0 <= bucket.attended_periods <= bucket.counted_periods


@given(cases(), st.data())
def test_record_order_cannot_change_the_ledger(case: Case, data: st.DataObject) -> None:
    shuffled = data.draw(st.permutations(case.records))
    assert case.ledger(list(shuffled)) == case.ledger(case.records)


@given(cases(), st.data())
def test_each_occurrence_counts_at_most_once(case: Case, data: st.DataObject) -> None:
    duplicate = data.draw(st.sampled_from(case.records))
    with pytest.raises(ValueError, match="duplicate attendance record"):
        case.ledger([*case.records, duplicate])


@given(cases(), st.integers(1, 12), st.integers(1, 6))
def test_classes_after_cutoff_do_not_affect_totals(case: Case, days_late: int, weight: int) -> None:
    late_date = case.cutoff + timedelta(days=days_late)
    semester = Semester(
        id="semester",
        label="Semester",
        start_date=START,
        end_date=late_date,
        exam_cutoff_date=case.cutoff,
        rule_pack_id=RULES.id,
        rule_pack_version=RULES.version,
    )
    sessions = [
        ExtraSession(
            id=f"class-{index}",
            subject_id="lab",
            date=item.date,
            start_time=time(9 + index % 2),
            periods=item.weight,
        )
        for index, item in enumerate(case.schedule)
    ]
    timetable = Timetable(
        schema_version=1,
        id="timetable",
        revision=1,
        semester_id=semester.id,
        subjects=[Subject(id="lab", name="Lab", kind="lab")],
        extra_sessions=[
            *sessions,
            ExtraSession(
                id="late", subject_id="lab", date=late_date, start_time=time(9), periods=weight
            ),
        ],
    )
    schedule = expand_schedule(semester, timetable, RULES, START, late_date)
    assert schedule == tuple(case.schedule)
    at_cutoff = case.ledger(case.records)
    after_cutoff = build_ledger(case.snapshot, case.records, schedule, RULES, late_date)
    assert after_cutoff == replace(at_cutoff, evaluated_at=late_date)


@given(cases(), st.data())
def test_marking_cancelled_twice_matches_marking_once(case: Case, data: st.DataObject) -> None:
    index = data.draw(st.integers(0, len(case.records) - 1))
    original = case.records[index]
    current = {record.occurrence_id: record for record in case.records}
    current[original.occurrence_id] = original.model_copy(update={"status": "cancelled"})
    once = case.ledger(list(current.values()))
    current[original.occurrence_id] = current[original.occurrence_id].model_copy(
        update={"status": "cancelled"}
    )
    assert case.ledger(list(current.values())) == once
    assert once == case.ledger(case.records[:index] + case.records[index + 1 :])
