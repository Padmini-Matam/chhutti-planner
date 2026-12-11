"""Combine opening attendance with dated records in the rule's scope."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from fractions import Fraction
from typing import Literal

from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    ODRules,
    PeriodRange,
    RulePack,
)
from chhutti.engine.schedule import Occurrence

OD_NOT_RECOGNISED = "OD is not recognised by this rule pack."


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
    unknown_periods: int = 0
    opening_worst_case: tuple[int, int] | None = None
    unapproved_od_periods: int = 0
    opening_best_case: tuple[int, int] | None = None

    @property
    def attended_periods(self) -> int | None:
        """Return the updated point total when the snapshot supplies one."""
        if self.quality != "exact" or self.opening is None or self.opening.attended_periods is None:
            return None
        return self.opening.attended_periods + self.record_attended_periods

    @property
    def counted_periods(self) -> int | None:
        """Return the updated point total when the snapshot supplies one."""
        if self.quality != "exact" or self.opening is None or self.opening.counted_periods is None:
            return None
        return self.opening.counted_periods + self.record_counted_periods

    @property
    def attended_range(self) -> PeriodRange | None:
        """Return the attended bounds including the possible unknown classes."""
        if self.quality != "estimate" or self.opening is None:
            return None
        return self._updated_range(
            self.opening.attended_range, self.opening.attended_periods, self.record_attended_periods
        )

    @property
    def counted_range(self) -> PeriodRange | None:
        """Return the counted bounds including the possible unknown classes."""
        if self.quality != "estimate" or self.opening is None:
            return None
        return self._updated_range(
            self.opening.counted_range, self.opening.counted_periods, self.record_counted_periods
        )

    def _updated_range(
        self, opening: PeriodRange | None, exact: int | None, recorded: int
    ) -> PeriodRange | None:
        if opening is not None:
            minimum, maximum = opening.minimum, opening.maximum
        elif exact is not None:
            minimum = maximum = exact
        else:
            return None
        return PeriodRange(
            minimum=minimum + recorded,
            maximum=maximum + recorded + self.unknown_periods,
        )

    @property
    def worst_case_totals(self) -> tuple[int, int] | None:
        """Return the minimum attended and maximum counted as one feasible pair."""
        if self.opening_worst_case is not None:
            attended, counted = self.opening_worst_case
            return (
                attended + self.record_attended_periods,
                counted + self.record_counted_periods + self.unknown_periods,
            )
        attended_range, counted_range = self.attended_range, self.counted_range
        if attended_range is not None and counted_range is not None:
            return attended_range.minimum, counted_range.maximum
        attended, counted = self.attended_periods, self.counted_periods
        if attended is not None and counted is not None:
            return attended, counted
        return None

    @property
    def worst_case(self) -> Fraction | None:
        """Return the exact worst-case attendance ratio when defined."""
        totals = self.worst_case_totals
        if totals is None or totals[1] == 0:
            return None
        return Fraction(*totals)

    @property
    def best_case_totals(self) -> tuple[int, int] | None:
        """Return feasible totals for the highest attendance ratio of an estimate."""
        if self.quality != "estimate" or self.opening is None:
            return None
        opening = self.opening_best_case or _best_opening_totals(self.opening)
        if opening is None:
            return None
        attended = opening[0] + self.record_attended_periods + self.unknown_periods
        counted = opening[1] + self.record_counted_periods + self.unknown_periods
        worst = self.worst_case_totals
        if counted == 0 and worst is not None and worst[1] > 0:
            # A possible 0/0 is undefined. The best defined ratio here is zero.
            return 0, 1
        return attended, counted

    @property
    def excluded_od_periods(self) -> int:
        """Return known OD exclusions from the opening bucket and later records."""
        opening_od = self.opening.excluded_od_periods if self.opening is not None else 0
        return opening_od + self.record_od_periods


@dataclass(frozen=True)
class LedgerResult:
    """Ledger buckets, attendance quality and OD history for a given evaluation date."""

    evaluated_at: date
    quality: Literal["exact", "estimate", "unknown"]
    buckets: tuple[LedgerBucket, ...]
    opening_od_days_used: int | None
    approved_od_dates: frozenset[date]
    conditional_od_records: int
    warnings: tuple[str, ...] = ()
    unapproved_od_dates: frozenset[date] = frozenset()
    unresolved_occurrences: tuple[Occurrence, ...] = ()

    @property
    def unknown_records(self) -> int:
        """Count unresolved classes in the evaluation window."""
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
    unknown_periods: int = 0
    unapproved_od: int = 0


def od_day_cap(rules: ODRules, teaching_day_cap: int | None) -> int | None:
    """Resolve the configured semester cap in days when its size is known."""
    weeks = rules.max_weeks_per_semester
    if weeks is None or weeks == 0:
        return weeks
    return weeks * 7 if rules.cap_basis == "calendar_days" else teaching_day_cap


def apply_attendance_records(
    ledger: LedgerResult,
    records: Iterable[tuple[Occurrence, AttendanceRecord]],
    rule_pack: RulePack,
    through: date,
) -> LedgerResult:
    """Add matched, distinct occurrence records after the ledger date through a later date."""
    totals: defaultdict[str | None, _RecordTotals] = defaultdict(_RecordTotals)
    approved_od_dates = set(ledger.approved_od_dates)
    unapproved_od_dates = set(ledger.unapproved_od_dates)
    conditional_od_records = ledger.conditional_od_records
    unresolved = list(ledger.unresolved_occurrences)
    warnings = set(ledger.warnings)
    for occurrence, record in records:
        if not ledger.evaluated_at < occurrence.date <= through:
            continue
        bucket_id = occurrence.subject_id if rule_pack.scope == "per_subject" else None
        bucket = totals[bucket_id]
        weight = occurrence.weight
        if record.status == "unknown":
            bucket.unknown += 1
            bucket.unknown_periods += weight
            unresolved.append(occurrence)
        elif record.status == "od" and record.approved and rule_pack.od.enabled:
            bucket.od += weight
            approved_od_dates.add(occurrence.date)
        elif record.status != "cancelled":
            bucket.counted += weight
            if record.status == "present":
                bucket.attended += weight
            elif record.status == "od":
                if not rule_pack.od.enabled:
                    warnings.add(OD_NOT_RECOGNISED)
                else:
                    conditional_od_records += 1
                    bucket.unapproved_od += weight
                    unapproved_od_dates.add(occurrence.date)

    buckets = list(ledger.buckets)
    existing_subjects = {bucket.subject_id for bucket in buckets}
    buckets.extend(
        LedgerBucket(subject_id, "unknown", None, 0, 0, 0, 0)
        for subject_id in totals
        if subject_id not in existing_subjects
    )
    updated_buckets = []
    for bucket in buckets:
        changes = totals[bucket.subject_id]
        quality = "estimate" if bucket.quality == "exact" and changes.unknown else bucket.quality
        updated_buckets.append(
            replace(
                bucket,
                quality=quality,
                record_attended_periods=bucket.record_attended_periods + changes.attended,
                record_counted_periods=bucket.record_counted_periods + changes.counted,
                record_od_periods=bucket.record_od_periods + changes.od,
                unknown_records=bucket.unknown_records + changes.unknown,
                unknown_periods=bucket.unknown_periods + changes.unknown_periods,
                unapproved_od_periods=bucket.unapproved_od_periods + changes.unapproved_od,
            )
        )
    quality = ledger.quality
    if quality == "exact" and any(bucket.unknown_records for bucket in updated_buckets):
        quality = "estimate"
    return replace(
        ledger,
        evaluated_at=through,
        quality=quality,
        buckets=tuple(updated_buckets),
        approved_od_dates=frozenset(approved_od_dates),
        unapproved_od_dates=frozenset(unapproved_od_dates),
        conditional_od_records=conditional_od_records,
        warnings=tuple(sorted(warnings)),
        unresolved_occurrences=tuple(unresolved),
    )


def _best_opening_totals(bucket: AttendanceBucket) -> tuple[int, int] | None:
    attended_range, counted_range = bucket.attended_range, bucket.counted_range
    if attended_range is not None and counted_range is not None:
        attended = min(attended_range.maximum, counted_range.maximum)
        return attended, max(attended, counted_range.minimum)
    if bucket.attended_periods is not None and bucket.counted_periods is not None:
        return bucket.attended_periods, bucket.counted_periods
    return None


def _aggregate_opening(
    snapshot: AttendanceSnapshot, subject_ids: set[str]
) -> tuple[AttendanceBucket, tuple[int, int] | None, tuple[int, int] | None]:
    if snapshot.scope == "aggregate":
        return snapshot.buckets[0], None, None

    # Missing subject history also makes a whole-semester total incomplete.
    complete = subject_ids <= {bucket.subject_id for bucket in snapshot.buckets}
    buckets = snapshot.buckets
    opening = {"excluded_od_periods": sum(bucket.excluded_od_periods for bucket in buckets)}
    worst_case = best_case = None
    if complete and snapshot.quality == "exact":
        opening["attended_periods"] = sum(bucket.attended_periods or 0 for bucket in buckets)
        opening["counted_periods"] = sum(bucket.counted_periods or 0 for bucket in buckets)
    elif complete and snapshot.quality == "estimate":
        worst_case = (
            sum(bucket.attended_range.minimum for bucket in buckets if bucket.attended_range),
            sum(bucket.counted_range.maximum for bucket in buckets if bucket.counted_range),
        )
        best_pairs = [
            pair for bucket in buckets if (pair := _best_opening_totals(bucket)) is not None
        ]
        best_case = (sum(a for a, _ in best_pairs), sum(t for _, t in best_pairs))
    return AttendanceBucket(**opening), worst_case, best_case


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

    Supply a schedule covering all active records. Cancelled records may refer to
    occurrences already removed from the schedule. Records outside the evaluation
    window contribute no attendance. Scheduled classes in the window without
    records contribute as unknown. Supply timetable subject IDs for subjects
    absent from both the schedule and snapshot.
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
    opening_worst_case = opening_best_case = None
    if rule_pack.scope == "aggregate":
        opening, opening_worst_case, opening_best_case = _aggregate_opening(snapshot, subjects)
        openings: dict[str | None, AttendanceBucket | None] = {None: opening}
    else:
        by_subject = {bucket.subject_id: bucket for bucket in snapshot.buckets}
        openings = {subject_id: by_subject.get(subject_id) for subject_id in sorted(subjects)}

    matched_records: dict[str, AttendanceRecord] = {}
    seen: set[str] = set()
    for record in records:
        occurrence_id = record.occurrence_id
        if occurrence_id in seen:
            raise ValueError(f"duplicate attendance record: {occurrence_id}")
        seen.add(occurrence_id)
        occurrence = occurrences.get(occurrence_id)
        if occurrence is None:
            if record.status == "cancelled":
                continue
            raise ValueError(f"unknown occurrence ID: {occurrence_id}")
        if record.date != occurrence.date or record.subject_id != occurrence.subject_id:
            raise ValueError(f"record date or subject does not match occurrence: {occurrence_id}")
        matched_records[occurrence_id] = record

    dated_records = []
    for occurrence_id, occurrence in occurrences.items():
        if snapshot.as_of < occurrence.date <= evaluation_date:
            record = matched_records.get(occurrence_id)
            if record is None:
                record = AttendanceRecord(
                    occurrence_id=occurrence_id,
                    date=occurrence.date,
                    subject_id=occurrence.subject_id,
                    status="unknown",
                )
            dated_records.append((occurrence, record))

    buckets = []
    for subject_id, opening in openings.items():
        quality = "unknown"
        if opening_worst_case is not None or (
            opening is not None
            and (opening.attended_periods is not None or opening.attended_range is not None)
        ):
            quality = snapshot.quality
        if opening is not None:
            opening = opening.model_copy(deep=True)
            if snapshot.quality == "exact":
                opening.attended_range = opening.counted_range = None
        buckets.append(
            LedgerBucket(
                subject_id,
                quality,
                opening,
                0,
                0,
                0,
                0,
                opening_worst_case=opening_worst_case,
                opening_best_case=opening_best_case,
            )
        )
    opening_ledger = LedgerResult(
        snapshot.as_of,
        snapshot.quality,
        tuple(buckets),
        snapshot.od_days_used,
        frozenset(),
        0,
    )
    return apply_attendance_records(opening_ledger, dated_records, rule_pack, evaluation_date)
