"""Validated input and result contracts for the attendance engine."""

from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal
from unicodedata import category

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


def _parse_percentage(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, str, Decimal)):
        raise ValueError("percentage must be an int, str, or Decimal")
    try:
        return Decimal(value)
    except InvalidOperation as error:
        raise ValueError("percentage must be a valid decimal number") from error


Percentage = Annotated[Decimal, BeforeValidator(_parse_percentage)]


def validate_user_text(value: str) -> str:
    """Require literal, single-line input that cannot begin a spreadsheet formula."""
    if any(
        category(char) in {"Cc", "Cs", "Zl", "Zp"}
        or (category(char) == "Cf" and char not in "\u200c\u200d")
        for char in value
    ):
        raise ValueError("Use single-line text without control characters.")
    prefix = value.replace("\u200c", "").replace("\u200d", "").lstrip()
    if prefix.startswith(("=", "+", "-", "@")):
        raise ValueError("Text cannot start with a spreadsheet formula character (=, +, -, @).")
    return value


UserText = Annotated[str, AfterValidator(validate_user_text)]


class StrictModel(BaseModel):
    """Base contract that rejects misspelled and unknown fields."""

    model_config = ConfigDict(extra="forbid", strict=True)


class Semester(StrictModel):
    """Dates and rule identity for one semester."""

    id: UserText
    label: UserText
    start_date: date
    end_date: date
    exam_cutoff_date: date
    timezone: UserText = "Asia/Kolkata"
    rule_pack_id: UserText
    rule_pack_version: int = Field(ge=1)
    holidays: list[date] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_dates(self) -> "Semester":
        """Require the exam cutoff within the semester."""
        if not self.start_date <= self.exam_cutoff_date <= self.end_date:
            raise ValueError("semester dates must satisfy start <= cutoff <= end")
        return self


class Subject(StrictModel):
    """One separately identifiable theory or lab component."""

    id: UserText
    name: UserText
    kind: Literal["theory", "lab"]


class Slot(StrictModel):
    """A recurring weekly class slot."""

    id: UserText
    subject_id: UserText
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    periods: int = Field(gt=0)

    @model_validator(mode="after")
    def check_time(self) -> "Slot":
        """Require a positive time interval."""
        if self.start_time.tzinfo is not None or self.end_time.tzinfo is not None:
            raise ValueError("class times must use local time without a UTC offset")
        if self.start_time >= self.end_time:
            raise ValueError("slot start must precede end")
        return self


class ExtraSession(StrictModel):
    """An explicitly scheduled extra class."""

    id: UserText
    subject_id: UserText
    date: date
    start_time: time
    periods: int = Field(gt=0)

    @field_validator("start_time")
    @classmethod
    def check_time(cls, value: time) -> time:
        """Require the semester's local time for a dated class."""
        if value.tzinfo is not None:
            raise ValueError("class times must use local time without a UTC offset")
        return value


class Timetable(StrictModel):
    """Subjects and recurring or extra class sessions."""

    schema_version: int = Field(ge=1)
    id: UserText
    revision: int = Field(ge=1)
    semester_id: UserText
    subjects: list[Subject]
    slots: list[Slot] = Field(default_factory=list)
    extra_sessions: list[ExtraSession] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_references(self) -> "Timetable":
        """Reject duplicate IDs, missing subjects and overlapping weekly slots."""
        subject_ids = {item.id for item in self.subjects}
        if len(subject_ids) != len(self.subjects):
            raise ValueError("duplicate subject IDs")
        sessions = [*self.slots, *self.extra_sessions]
        if len({item.id for item in sessions}) != len(sessions):
            raise ValueError("duplicate class IDs")
        if any(item.subject_id not in subject_ids for item in sessions):
            raise ValueError("class references unknown subject")
        for weekday in range(7):
            day_slots = sorted(
                (slot for slot in self.slots if slot.weekday == weekday),
                key=lambda slot: slot.start_time,
            )
            if any(
                left.end_time > right.start_time
                for left, right in zip(day_slots, day_slots[1:], strict=False)
            ):
                raise ValueError("overlapping slots on the same weekday")
        return self


class RuleSource(StrictModel):
    """Evidence or assumption behind a rule pack."""

    kind: Literal["official", "interview", "assumption"]
    url: UserText | None = None
    note: UserText


class Thresholds(StrictModel):
    """Normal attendance thresholds in percent."""

    aggregate_pct: Percentage | None = Field(default=None, ge=0, le=100, decimal_places=2)
    theory_pct: Percentage | None = Field(default=None, ge=0, le=100, decimal_places=2)
    lab_pct: Percentage | None = Field(default=None, ge=0, le=100, decimal_places=2)


class CountingRules(StrictModel):
    """How sessions contribute to counted attendance."""

    mode: Literal["periods", "sessions"]
    default_theory_periods: int = Field(gt=0)
    default_lab_periods: int = Field(gt=0)


class RoundingRules(StrictModel):
    """Eligibility and display rounding settings."""

    eligibility: Literal["exact", "floor", "ceil", "half_up"]
    digits: int = Field(ge=0, le=4)
    display_digits: int = Field(ge=0, le=4)
    confirmed: bool = False


class CondonationRules(StrictModel):
    """Conditional attendance relief policy."""

    enabled: bool
    minimum_pct: Percentage | None = Field(default=None, ge=0, le=100, decimal_places=2)
    grounds: tuple[UserText, ...] = ()
    fee_inr: int | None = Field(default=None, ge=0)
    requires_approval: bool = True
    requires_certificate: bool = True

    @field_validator("grounds", mode="before")
    @classmethod
    def _accept_list(cls, value: object) -> object:
        return tuple(value) if isinstance(value, list) else value


class ODRules(StrictModel):
    """On-duty absence treatment and cap."""

    enabled: bool
    treatment: Literal["exclude_denominator"] = "exclude_denominator"
    requires_prior_approval: bool = True
    max_weeks_per_semester: int | None = Field(default=None, ge=0)
    cap_basis: Literal["calendar_days", "teaching_days"] = "calendar_days"
    cap_basis_confirmed: bool = False


class CutoffRules(StrictModel):
    """Source and inclusivity of the exam cutoff."""

    source: Literal["semester.exam_cutoff_date"] = "semester.exam_cutoff_date"
    inclusive: bool = True


class RulePack(StrictModel):
    """Versioned university attendance policy."""

    schema_version: int = Field(ge=1)
    id: UserText
    version: int = Field(ge=1)
    label: UserText
    status: Literal["draft", "illustrative", "verified", "custom"]
    sources: list[RuleSource]
    scope: Literal["aggregate", "per_subject"]
    thresholds: Thresholds
    counting: CountingRules
    rounding: RoundingRules
    condonation: CondonationRules
    od: ODRules
    cutoff: CutoffRules
    assumptions: list[UserText] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_scope(self) -> "RulePack":
        """Validate the thresholds and condonation policy for the selected scope."""
        if self.scope == "aggregate" and self.thresholds.aggregate_pct is None:
            raise ValueError("aggregate scope requires aggregate_pct")
        if self.scope == "per_subject" and (
            self.thresholds.theory_pct is None or self.thresholds.lab_pct is None
        ):
            raise ValueError("per-subject scope requires theory_pct and lab_pct")
        minimum = self.condonation.minimum_pct
        if not self.condonation.enabled:
            if minimum is not None or self.condonation.fee_inr is not None:
                raise ValueError("disabled condonation requires null minimum_pct and fee_inr")
            return self

        if minimum is None:
            raise ValueError("enabled condonation requires minimum_pct")
        thresholds = [self.thresholds.theory_pct, self.thresholds.lab_pct]
        if self.scope == "aggregate":
            thresholds.append(self.thresholds.aggregate_pct)
        if any(threshold is not None and minimum >= threshold for threshold in thresholds):
            raise ValueError(
                "condonation minimum_pct must be strictly below every normal threshold"
            )
        return self


class PeriodRange(StrictModel):
    """Inclusive estimate of nonnegative periods."""

    minimum: int = Field(ge=0)
    maximum: int = Field(ge=0)

    @model_validator(mode="after")
    def check_order(self) -> "PeriodRange":
        """Require a nonempty range."""
        if self.minimum > self.maximum:
            raise ValueError("range minimum exceeds maximum")
        return self


class AttendanceBucket(StrictModel):
    """Opening attendance in one subject or the whole semester."""

    subject_id: UserText | None = None
    attended_periods: int | None = Field(default=None, ge=0)
    counted_periods: int | None = Field(default=None, ge=0)
    excluded_od_periods: int = Field(default=0, ge=0)
    attended_range: PeriodRange | None = None
    counted_range: PeriodRange | None = None

    @model_validator(mode="after")
    def check_counts(self) -> "AttendanceBucket":
        """Require feasible exact or estimated attendance."""
        if (self.attended_periods is None) != (self.counted_periods is None):
            raise ValueError("attended and counted periods must be supplied together")
        if self.attended_periods is not None and self.attended_periods > self.counted_periods:
            raise ValueError("attended periods exceed counted periods")
        if (self.attended_range is None) != (self.counted_range is None):
            raise ValueError("attended and counted ranges must be supplied together")
        if self.attended_range and self.attended_range.minimum > self.counted_range.maximum:
            raise ValueError("estimated attendance has no feasible pair")
        return self


class AttendanceSnapshot(StrictModel):
    """Attendance totals supplied by the student as of one date."""

    as_of: date
    scope: Literal["aggregate", "per_subject"]
    buckets: list[AttendanceBucket]
    quality: Literal["exact", "estimate", "unknown"]
    source: UserText
    od_days_used: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_buckets(self) -> "AttendanceSnapshot":
        """Keep bucket IDs unique and consistent with scope and quality."""
        ids = [bucket.subject_id for bucket in self.buckets]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate attendance bucket IDs")
        if self.scope == "aggregate" and (len(ids) != 1 or ids[0] is not None):
            raise ValueError("aggregate snapshot requires one overall bucket")
        if self.scope == "per_subject" and (not ids or any(id_ is None for id_ in ids)):
            raise ValueError("per-subject snapshot requires subject buckets")
        for bucket in self.buckets:
            if self.quality == "exact" and bucket.attended_periods is None:
                raise ValueError("exact snapshot requires counts")
            if self.quality == "estimate" and bucket.attended_range is None:
                raise ValueError("estimate snapshot requires ranges")
            if self.quality == "unknown" and (
                bucket.attended_periods is not None or bucket.attended_range is not None
            ):
                raise ValueError("unknown snapshot cannot contain attendance values")
        return self


class AttendanceRecord(StrictModel):
    """Student correction for a dated class occurrence."""

    occurrence_id: UserText
    date: date
    subject_id: UserText
    status: Literal["present", "absent", "cancelled", "medical", "od", "unknown"]
    approved: bool = False
    note: UserText | None = None


class LeavePlan(StrictModel):
    """Proposed leave and forecast horizon."""

    id: UserText
    start_date: date
    end_date: date
    leave_type: Literal["personal", "medical", "od"]
    approved: bool = False
    attend_until_date: date | None = None
    horizon_date: date | None = None
    safety_buffer_pp: Percentage = Field(default=Decimal("2"), ge=0, le=100)

    @model_validator(mode="after")
    def check_dates(self) -> "LeavePlan":
        """Require ordered dates and no overlap between attendance and leave."""
        if self.start_date > self.end_date:
            raise ValueError("leave dates are reversed")
        if self.horizon_date is not None and self.horizon_date < self.start_date:
            raise ValueError("forecast horizon is before start_date")
        if self.attend_until_date is not None and self.attend_until_date >= self.start_date:
            raise ValueError("attend_until_date must be before start_date")
        return self


class CalculationTrace(StrictModel):
    """Inputs and rule source behind a displayed number."""

    metric: str
    formula: str
    inputs: dict[str, Any]
    units: str
    rule_path: str
    source: str
    assumptions: list[str] = Field(default_factory=list)
    value: Decimal | int | None


class BucketResult(StrictModel):
    """Attendance result for one enforced policy bucket."""

    bucket_id: str
    A: int | None = Field(ge=0)
    T: int | None = Field(ge=0)
    raw_pct: Percentage | None = None
    eligibility_pct: Percentage | None = None
    display_pct: Percentage | None = None
    worst_case_pct: Percentage | None = None
    best_case_pct: Percentage | None = None
    unrecorded_only_count: int | None = Field(default=None, gt=0)
    threshold_pct: Percentage = Field(ge=0, le=100)
    margin_periods: Decimal | None
    class_weight: int | None = Field(default=None, gt=0)
    class_label: str | None = None
    margin_classes: Decimal | None = None
    safe_skip_periods: int | None = Field(ge=0)
    safe_skip_classes: int | None = Field(default=None, ge=0)
    next_class_skip_count: int | None = Field(ge=0)
    provisional_next_class_skip_count: int | None = Field(default=None, ge=0)
    counted_with_provisional_od: int | None = Field(default=None, ge=0)
    od_confirmation_needed: bool = False
    threshold_met: bool | None = None
    threshold_met_without_provisional_od: bool | None = None
    threshold_met_with_provisional_od: bool | None = None
    short_by_classes: int | None = Field(default=None, ge=0)
    recovery_class_count: int | None = Field(default=None, ge=0)
    buffer_threshold_pct: Percentage | None = Field(default=None, ge=0, le=100)
    buffer_margin_periods: Decimal | None = None
    buffer_margin_classes: Decimal | None = None
    buffer_safe_skip_periods: int | None = Field(default=None, ge=0)
    buffer_safe_skip_classes: int | None = Field(default=None, ge=0)
    buffer_next_class_skip_count: int | None = Field(default=None, ge=0)
    close_to_line: bool = False
    in_condonation_band: bool = False
    conditional_fee_inr: int | None = Field(default=None, ge=0)
    quality: Literal["exact", "estimate", "unknown"]
    status: Literal["compliant", "conditional", "below_minimum", "unknown"]
    status_reason: str | None = None
    traces: list[CalculationTrace] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_totals(self) -> "BucketResult":
        """Prevent impossible result totals."""
        if (self.A is None) != (self.T is None):
            raise ValueError("attendance totals must both be known or both be unknown")
        if self.A is not None and self.T is not None and self.A > self.T:
            raise ValueError("attended periods exceed counted periods")
        return self


class DashboardResult(StrictModel):
    """Results and warnings for the current attendance snapshot."""

    evaluated_at: date
    buckets: list[BucketResult]
    overall_status: Literal["compliant", "conditional", "below_minimum", "unknown"]
    warnings: list[str] = Field(default_factory=list)
    conditional_fee_inr: int | None = Field(default=None, ge=0)
    next_class_skip_count: int | None = Field(default=None, ge=0)
    buffer_next_class_skip_count: int | None = Field(default=None, ge=0)
    traces: list[CalculationTrace] = Field(default_factory=list)


class TimelinePoint(StrictModel):
    """A dated dashboard state within a simulation."""

    date: date
    result: DashboardResult


class MissedOccurrence(StrictModel):
    """A scheduled class the forecast assumes the student misses."""

    occurrence_id: str
    date: date
    subject_id: str
    periods: int = Field(gt=0)


class BucketChange(StrictModel):
    """Change from the evaluation-date baseline to the forecast horizon."""

    bucket_id: str
    attended_periods: int
    counted_periods: int
    percentage_points: Decimal | None
    traces: list[CalculationTrace]


class RecoveryRequirement(StrictModel):
    """Additional attended periods at the exact threshold or rounded 100% target."""

    bucket_id: str
    required_periods: int | None = Field(ge=0)
    trace: CalculationTrace


class RecoveryResult(StrictModel):
    """Earliest passing date and the period targets supporting it."""

    date: date | None
    status: Literal[
        "found",
        "already passing",
        "not before cutoff",
        "not before horizon",
        "impossible",
        "unknown",
    ]
    reason: str
    requirements_as_of: date
    requirements: list[RecoveryRequirement]
    trace: CalculationTrace


class SimulationResult(StrictModel):
    """Baseline and projected leave outcomes."""

    baseline: DashboardResult
    projected: DashboardResult
    post_leave: DashboardResult | None = None
    missed_occurrences: list[MissedOccurrence] = Field(default_factory=list)
    pre_leave_missed_occurrences: list[MissedOccurrence] = Field(default_factory=list)
    bucket_changes: list[BucketChange] = Field(default_factory=list)
    timeline: list[TimelinePoint] = Field(default_factory=list)
    recovery_date: date | None = None
    recovery_reason: str
    recovery: RecoveryResult | None = None
    warnings: list[str] = Field(default_factory=list)
    traces: list[CalculationTrace] = Field(default_factory=list)


class BestDayOption(StrictModel):
    """One ranked candidate leave window."""

    start: date
    end: date
    missed_periods: int = Field(ge=0)
    limiting_buckets: list[str] = Field(default_factory=list)
    status: Literal["compliant", "conditional", "below_minimum", "unknown"]
    traces: list[CalculationTrace] = Field(default_factory=list)


class BestDaysResult(StrictModel):
    """Ranked date windows for optional best-days search."""

    options: list[BestDayOption] = Field(default_factory=list)


class CalendarOccurrence(StrictModel):
    """A dated calendar event with a reason."""

    occurrence_id: str
    start: datetime
    end: datetime
    reason: str


class CalendarResult(StrictModel):
    """Optional calendar output and assumptions."""

    occurrences: list[CalendarOccurrence] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
