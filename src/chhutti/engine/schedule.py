"""Expand a timetable into weighted classes on actual teaching dates."""

from collections.abc import Set
from dataclasses import dataclass
from datetime import date, time
from typing import Literal

from chhutti.engine.models import ExtraSession, RulePack, Semester, Slot, Timetable
from chhutti.engine.rules import occurrence_weight


@dataclass(frozen=True)
class Occurrence:
    """A dated class with its attendance weight and timetable source."""

    occurrence_id: str
    date: date
    subject_id: str
    kind: Literal["theory", "lab"]
    weight: int
    source: Literal["weekly", "extra"]
    periods: int | None = None

    @property
    def scheduled_periods(self) -> int:
        """Return the timetable duration in periods before attendance weighting."""
        return self.periods if self.periods is not None else self.weight


@dataclass(frozen=True)
class ScheduledClassList:
    """The scheduled classes behind a trace, in calculation order."""

    occurrences: tuple[Occurrence, ...]

    @property
    def class_count(self) -> int:
        """Return the number of scheduled classes."""
        return len(self.occurrences)

    @property
    def period_count(self) -> int:
        """Return scheduled periods, including for rules that count sessions."""
        return sum(item.scheduled_periods for item in self.occurrences)


def last_counted_day(semester: Semester, rule_pack: RulePack) -> date | None:
    """Return the final date allowed by the cutoff, or None for an empty window."""
    ordinal = semester.exam_cutoff_date.toordinal() - int(not rule_pack.cutoff.inclusive)
    return date.fromordinal(ordinal) if ordinal >= semester.start_date.toordinal() else None


def extra_weekly_conflicts(
    semester: Semester, timetable: Timetable, rule_pack: RulePack
) -> tuple[list[tuple[ExtraSession, Slot]], list[tuple[ExtraSession, Slot]]]:
    """Find extra starts inside weekly classes and earlier extras needing an end-time check."""
    definite: list[tuple[ExtraSession, Slot]] = []
    uncertain: list[tuple[ExtraSession, Slot]] = []
    cutoff = last_counted_day(semester, rule_pack)
    if cutoff is None:
        return definite, uncertain
    holidays = set(semester.holidays)
    by_weekday = {
        day: sorted(
            (slot for slot in timetable.slots if slot.weekday == day),
            key=lambda slot: slot.start_time,
        )
        for day in range(7)
    }
    for extra in timetable.extra_sessions:
        if not semester.start_date <= extra.date <= cutoff or extra.date in holidays:
            continue
        slots = by_weekday[extra.date.weekday()]
        overlap = next(
            (slot for slot in slots if slot.start_time <= extra.start_time < slot.end_time), None
        )
        if overlap is not None:
            definite.append((extra, overlap))
        else:
            # ExtraSession records a start and periods, but has no end time.
            following = next((slot for slot in slots if extra.start_time < slot.start_time), None)
            if following is not None:
                uncertain.append((extra, following))
    return definite, uncertain


def validate_snapshot_date(
    semester: Semester, rule_pack: RulePack, as_of: date, today: date
) -> None:
    """Require a snapshot date within the counted semester through today."""
    last = last_counted_day(semester, rule_pack)
    if last is None:
        raise ValueError("There are no counted days before this semester's exam cutoff.")
    latest = min(today, last)
    if latest < semester.start_date:
        raise ValueError("No attendance dates are available before the semester starts.")
    if as_of > latest:
        limit = "today" if today <= last else "the last counted day under your rules"
        raise ValueError(f"Choose an attendance date on or before {latest:%d/%m/%Y} ({limit}).")
    if as_of < semester.start_date:
        raise ValueError(f"Choose an attendance date on or after {semester.start_date:%d/%m/%Y}.")


def expand_schedule(
    semester: Semester,
    timetable: Timetable,
    rule_pack: RulePack,
    start: date,
    end: date,
    *,
    cancelled_occurrence_ids: Set[str] = frozenset(),
) -> tuple[Occurrence, ...]:
    """Return uncancelled occurrences in date and start-time order within the window."""
    if start > end:
        raise ValueError("schedule start must be on or before its end")
    if timetable.semester_id != semester.id:
        raise ValueError("timetable belongs to a different semester")

    first = max(start, semester.start_date)
    cutoff = last_counted_day(semester, rule_pack)
    if cutoff is None:
        return ()
    last = min(end, cutoff).toordinal()
    kinds = {subject.id: subject.kind for subject in timetable.subjects}
    holidays = set(semester.holidays)
    classes: list[tuple[time, Occurrence]] = []

    for slot in timetable.slots:
        offset = (slot.weekday - first.weekday()) % 7
        for ordinal in range(first.toordinal() + offset, last + 1, 7):
            day = date.fromordinal(ordinal)
            if day not in holidays:
                occurrence = Occurrence(
                    f"{slot.id}@{day}",
                    day,
                    slot.subject_id,
                    kinds[slot.subject_id],
                    occurrence_weight(rule_pack, slot.periods),
                    "weekly",
                    periods=slot.periods,
                )
                classes.append((slot.start_time, occurrence))

    for session in timetable.extra_sessions:
        if first <= session.date and session.date.toordinal() <= last:
            occurrence = Occurrence(
                f"{session.id}@{session.date}",
                session.date,
                session.subject_id,
                kinds[session.subject_id],
                occurrence_weight(rule_pack, session.periods),
                "extra",
                periods=session.periods,
            )
            classes.append((session.start_time, occurrence))

    classes.sort(key=lambda item: (item[1].date, item[0], item[1].occurrence_id))
    return tuple(
        occurrence
        for _, occurrence in classes
        if occurrence.occurrence_id not in cancelled_occurrence_ids
    )
