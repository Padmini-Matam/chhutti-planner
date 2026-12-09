"""Combine opening attendance with dated records in the rule's scope."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Literal

from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    PeriodRange,
    RulePack,
)
from chhutti.engine.schedule import Occurrence


@dataclass(frozen=True)
class LedgerBucket:
    """Opening history and known record contributions for one rule bucket."""

    subject_id: str | None
    quality: Literal["exact", "estimate", "unknown"]
    opening: AttendanceBucket | None
    record_attended_periods: int
    record_counted_periods: int
    record_od_periods: int
    unknown_records: int

    @property
    def attended_periods(self) -> int | None:
        """Return the updated point total when the snapshot supplies one."""
        if self.opening is None or self.opening.attended_periods is None:
            return None
        return self.opening.attended_periods + self.record_attended_periods

    @property
    def counted_periods(self) -> int | None:
        """Return the updated point total when the snapshot supplies one."""
        if self.opening is None or self.opening.counted_periods is None:
            return None
        return self.opening.counted_periods + self.record_counted_periods

    @property
    def attended_range(self) -> PeriodRange | None:
        """Shift the opening attendance range by the recorded attended weight."""
        if self.opening is None or self.opening.attended_range is None:
            return None
        opening = self.opening.attended_range
        return PeriodRange(
            minimum=opening.minimum + self.record_attended_periods,
            maximum=opening.maximum + self.record_attended_periods,
        )

    @property
    def counted_range(self) -> PeriodRange | None:
        """Shift the opening counted range by the recorded counted weight."""
        if self.opening is None or self.opening.counted_range is None:
            return None
        opening = self.opening.counted_range
        return PeriodRange(
            minimum=opening.minimum + self.record_counted_periods,
            maximum=opening.maximum + self.record_counted_periods,
        )

    @property
    def excluded_od_periods(self) -> int:
        """Return known OD exclusions from the opening bucket and later records."""
        opening_od = self.opening.excluded_od_periods if self.opening is not None else 0
        return opening_od + self.record_od_periods


@dataclass(frozen=True)
class LedgerResult:
    """Ledger buckets, snapshot quality and OD history for a given evaluation date."""

    evaluated_at: date
    quality: Literal["exact", "estimate", "unknown"]
    buckets: tuple[LedgerBucket, ...]
    opening_od_days_used: int | None
    approved_od_dates: frozenset[date]
    conditional_od_records: int

    @property
    def unknown_records(self) -> int:
        """Count explicit unknown records in the evaluation window."""
        return sum(bucket.unknown_records for bucket in self.buckets)

    @property
    def od_days_used(self) -> int | None:
        """Count distinct approved OD dates when the opening day total is known."""
        if self.opening_od_days_used is None:
            return None
        return self.opening_od_days_used + len(self.approved_od_dates)


@dataclass
class _RecordTotals:
    attended: int = 0
    counted: int = 0
    od: int = 0
    unknown: int = 0


def _aggregate_opening(snapshot: AttendanceSnapshot, subject_ids: set[str]) -> AttendanceBucket:
    if snapshot.scope == "aggregate":
        return snapshot.buckets[0]

    # Missing subject history also makes a whole-semester total incomplete.
    complete = subject_ids <= {bucket.subject_id for bucket in snapshot.buckets}
    buckets = snapshot.buckets
    opening = {"excluded_od_periods": sum(bucket.excluded_od_periods for bucket in buckets)}
    counts = [(bucket.attended_periods, bucket.counted_periods) for bucket in buckets]
    if complete and all(a is not None and t is not None for a, t in counts):
        opening["attended_periods"] = sum(a for a, _ in counts if a is not None)
        opening["counted_periods"] = sum(t for _, t in counts if t is not None)

    ranges = [(bucket.attended_range, bucket.counted_range) for bucket in buckets]
    if complete and all(a is not None and t is not None for a, t in ranges):
        feasible = [(a, t) for a, t in ranges if a is not None and t is not None]
        return AttendanceBucket.model_validate(
            {
                **opening,
                "attended_range": {
                    "minimum": sum(a.minimum for a, _ in feasible),
                    "maximum": sum(min(a.maximum, t.maximum) for a, t in feasible),
                },
                "counted_range": {
                    "minimum": sum(max(a.minimum, t.minimum) for a, t in feasible),
                    "maximum": sum(t.maximum for _, t in feasible),
                },
            }
        )
    return AttendanceBucket(**opening)


def build_ledger(
    snapshot: AttendanceSnapshot,
    records: Iterable[AttendanceRecord],
    schedule: Iterable[Occurrence],
    rule_pack: RulePack,
    evaluation_date: date,
    *,
    subject_ids: Iterable[str] = (),
) -> LedgerResult:
    """Update snapshot totals using one current record per occurrence.

    Supply a schedule covering all supplied records. Records outside the evaluation
    window are validated and contribute no attendance. Supply timetable subject IDs
    for subjects absent from both the schedule and snapshot. Approved OD records
    capture exclusions already granted.
    """
    if evaluation_date < snapshot.as_of:
        raise ValueError("evaluation date precedes the snapshot")

    occurrences: dict[str, Occurrence] = {}
    for occurrence in schedule:
        if occurrence.occurrence_id in occurrences:
            raise ValueError(f"duplicate scheduled occurrence ID: {occurrence.occurrence_id}")
        occurrences[occurrence.occurrence_id] = occurrence

    subjects = set(subject_ids)
    subjects.update(occurrence.subject_id for occurrence in occurrences.values())
    subjects.update(
        bucket.subject_id for bucket in snapshot.buckets if bucket.subject_id is not None
    )
    if rule_pack.scope == "aggregate":
        openings: dict[str | None, AttendanceBucket | None] = {
            None: _aggregate_opening(snapshot, subjects)
        }
    else:
        by_subject = {bucket.subject_id: bucket for bucket in snapshot.buckets}
        openings = {subject_id: by_subject.get(subject_id) for subject_id in sorted(subjects)}

    totals: defaultdict[str | None, _RecordTotals] = defaultdict(_RecordTotals)
    seen: set[str] = set()
    approved_od_dates: set[date] = set()
    conditional_od_records = 0
    for record in records:
        occurrence_id = record.occurrence_id
        if occurrence_id in seen:
            raise ValueError(f"duplicate attendance record: {occurrence_id}")
        seen.add(occurrence_id)
        occurrence = occurrences.get(occurrence_id)
        if occurrence is None:
            raise ValueError(f"unknown occurrence ID: {occurrence_id}")
        if record.date != occurrence.date or record.subject_id != occurrence.subject_id:
            raise ValueError(f"record date or subject does not match occurrence: {occurrence_id}")
        if not snapshot.as_of < occurrence.date <= evaluation_date:
            continue

        bucket_id = occurrence.subject_id if rule_pack.scope == "per_subject" else None
        bucket = totals[bucket_id]
        weight = occurrence.weight
        if record.status == "unknown":
            bucket.unknown += 1
        elif record.status == "od" and record.approved:
            bucket.od += weight
            approved_od_dates.add(occurrence.date)
        elif record.status != "cancelled":
            bucket.counted += weight
            if record.status == "present":
                bucket.attended += weight
            elif record.status == "od":
                conditional_od_records += 1

    buckets = []
    for subject_id, opening in openings.items():
        total = totals[subject_id]
        quality = "unknown"
        if opening is not None and (
            opening.attended_periods is not None or opening.attended_range is not None
        ):
            quality = snapshot.quality
        buckets.append(
            LedgerBucket(
                subject_id,
                quality,
                opening.model_copy(deep=True) if opening is not None else None,
                total.attended,
                total.counted,
                total.od,
                total.unknown,
            )
        )
    return LedgerResult(
        evaluation_date,
        snapshot.quality,
        tuple(buckets),
        snapshot.od_days_used,
        frozenset(approved_od_dates),
        conditional_od_records,
    )
