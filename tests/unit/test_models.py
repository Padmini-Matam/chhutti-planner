"""Contract validation tests using synthetic student data."""

from datetime import date, time
from decimal import Decimal

import pytest
from pydantic import ValidationError

from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceSnapshot,
    ExtraSession,
    LeavePlan,
    PeriodRange,
    RulePack,
    Semester,
    Slot,
    Subject,
    Thresholds,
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


def leave_plan_data() -> dict[str, object]:
    """Return a valid synthetic leave plan."""
    return {
        "id": "leave",
        "start_date": date(2026, 12, 2),
        "end_date": date(2026, 12, 3),
        "leave_type": "personal",
        "horizon_date": date(2026, 12, 20),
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
    assert LeavePlan(**leave_plan_data()).approved is False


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


def test_slot_and_extra_session_cannot_share_id() -> None:
    """Require a single class ID namespace across both session types."""
    data = timetable_data() | {
        "extra_sessions": [
            ExtraSession(
                id="a", subject_id="math", date=date(2026, 12, 6), start_time=time(9), periods=1
            )
        ],
    }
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


@pytest.mark.parametrize("field", ["aggregate_pct", "theory_pct", "lab_pct", "minimum_pct"])
def test_rule_pack_limits_threshold_precision(field: str) -> None:
    data = rule_data()
    if field == "minimum_pct":
        data["condonation"] = {"enabled": True, field: "66.666"}
        expected_path = rf"condonation\.{field}"
    else:
        data["thresholds"] = {"aggregate_pct": 75, field: "66.666"}
        expected_path = rf"thresholds\.{field}"
    with pytest.raises(ValidationError, match=expected_path) as error:
        RulePack.model_validate(data)
    assert error.value.errors()[0]["type"] == "decimal_max_places"


def test_rule_pack_accepts_fractional_thresholds_with_supported_precision() -> None:
    data = rule_data()
    data["thresholds"] = {"aggregate_pct": "75.5"}
    data["condonation"] = {"enabled": True, "minimum_pct": "66.66"}
    pack = RulePack.model_validate(data)
    assert pack.thresholds.aggregate_pct == Decimal("75.5")
    assert pack.condonation.minimum_pct == Decimal("66.66")


def test_per_subject_rule_requires_both_thresholds() -> None:
    """Require theory and lab thresholds for subject evaluation."""
    data = rule_data() | {"scope": "per_subject"}
    with pytest.raises(ValidationError, match="requires theory_pct and lab_pct"):
        RulePack(**data)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(75, Decimal("75")), ("72.5", Decimal("72.5")), (Decimal("65.25"), Decimal("65.25"))],
)
def test_percentage_accepts_exact_inputs(value: int | str | Decimal, expected: Decimal) -> None:
    """Convert integer and string percentages to Decimal and accept existing Decimals."""
    actual = Thresholds.model_validate({"aggregate_pct": value}).aggregate_pct
    assert isinstance(actual, Decimal)
    assert actual == expected


@pytest.mark.parametrize("value", [74.9, True])
def test_percentage_rejects_float_and_bool(value: float | bool) -> None:
    """Reject floating-point and boolean percentages."""
    with pytest.raises(ValidationError, match="percentage must be an int, str, or Decimal"):
        Thresholds.model_validate({"aggregate_pct": value})


@pytest.mark.parametrize("field", ["digits", "display_digits"])
@pytest.mark.parametrize("value", [-1, 9])
def test_rounding_digits_must_be_between_zero_and_four(field: str, value: int) -> None:
    data = rule_data()
    data["rounding"] = {"eligibility": "exact", "digits": 0, "display_digits": 4, field: value}

    with pytest.raises(ValidationError, match=rf"rounding\.{field}"):
        RulePack.model_validate(data)


@pytest.mark.parametrize("minimum", [75, 80])
def test_condonation_must_start_below_normal_threshold(minimum: int) -> None:
    data = rule_data()
    data["condonation"] = {"enabled": True, "minimum_pct": minimum}

    with pytest.raises(ValidationError, match="minimum_pct must be strictly below"):
        RulePack.model_validate(data)


@pytest.mark.parametrize("scope", ["aggregate", "per_subject"])
def test_condonation_must_start_below_applicable_lab_threshold(scope: str) -> None:
    data = rule_data()
    data["scope"] = scope
    data["thresholds"] = {"aggregate_pct": 80, "theory_pct": 80, "lab_pct": 75}
    data["condonation"] = {"enabled": True, "minimum_pct": 75}

    with pytest.raises(ValidationError, match="minimum_pct must be strictly below"):
        RulePack.model_validate(data)


def test_enabled_condonation_requires_a_minimum() -> None:
    data = rule_data()
    data["condonation"] = {"enabled": True}

    with pytest.raises(ValidationError, match="enabled condonation requires minimum_pct"):
        RulePack.model_validate(data)


@pytest.mark.parametrize(("field", "value"), [("minimum_pct", 65), ("fee_inr", 2000)])
def test_disabled_condonation_rejects_minimum_or_fee(field: str, value: int) -> None:
    data = rule_data()
    data["condonation"] = {"enabled": False, field: value}

    with pytest.raises(ValidationError, match="disabled condonation requires null"):
        RulePack.model_validate(data)


def test_stanley_documented_rule_pack() -> None:
    """Validate the Stanley example from docs/03_plan.md as a YAML-style mapping."""
    data = {
        "schema_version": 1,
        "id": "stanley-ou-2023",
        "version": 1,
        "label": "Stanley College (Autonomous, OU), 2023–24",
        "status": "draft",
        "sources": [
            {
                "kind": "official",
                "url": (
                    "https://www.stanley.edu.in/_files/ugd/"
                    "d15c6e_70850352057e42f1b20071753139de4f.pdf"
                ),
                "note": "Recorded in Understand; this preset uses the 2023–24 regulations.",
            },
            {"kind": "interview", "note": "2026 graduate reports a lab counts as three periods."},
        ],
        "scope": "aggregate",
        "thresholds": {"aggregate_pct": 75, "theory_pct": None, "lab_pct": None},
        "counting": {"mode": "periods", "default_theory_periods": 1, "default_lab_periods": 3},
        "rounding": {
            "eligibility": "exact",
            "digits": 0,
            "display_digits": 2,
            "confirmed": False,
        },
        "condonation": {
            "enabled": True,
            "minimum_pct": 65,
            "grounds": ["medical"],
            "fee_inr": 2000,
            "requires_approval": True,
            "requires_certificate": True,
        },
        "od": {
            "enabled": True,
            "treatment": "exclude_denominator",
            "requires_prior_approval": True,
            "max_weeks_per_semester": 4,
            "cap_basis": "calendar_days",
            "cap_basis_confirmed": False,
        },
        "cutoff": {"source": "semester.exam_cutoff_date", "inclusive": True},
        "assumptions": [
            "Exact comparison until rounding is confirmed.",
            "Four weeks provisionally means 28 distinct calendar days; confirm before OD advice.",
        ],
    }
    pack = RulePack.model_validate(data)
    assert pack.thresholds.aggregate_pct == Decimal("75")
    assert pack.condonation.minimum_pct == Decimal("65")


def test_per_subject_documented_rule_pack() -> None:
    """Validate the per-subject example from docs/03_plan.md as a YAML-style mapping."""
    data = {
        "schema_version": 1,
        "id": "per-subject-example",
        "version": 1,
        "label": "JNTU-style example — confirm with your college",
        "status": "illustrative",
        "sources": [
            {
                "kind": "assumption",
                "note": (
                    "User-supplied 75 percent per-subject example; no official source verified."
                ),
            },
        ],
        "scope": "per_subject",
        "thresholds": {"aggregate_pct": None, "theory_pct": 75, "lab_pct": 75},
        "counting": {"mode": "sessions", "default_theory_periods": 1, "default_lab_periods": 1},
        "rounding": {
            "eligibility": "exact",
            "digits": 0,
            "display_digits": 2,
            "confirmed": False,
        },
        "condonation": {
            "enabled": False,
            "minimum_pct": None,
            "grounds": [],
            "fee_inr": None,
            "requires_approval": True,
            "requires_certificate": True,
        },
        "od": {
            "enabled": False,
            "treatment": "exclude_denominator",
            "requires_prior_approval": True,
            "max_weeks_per_semester": None,
            "cap_basis": "calendar_days",
            "cap_basis_confirmed": False,
        },
        "cutoff": {"source": "semester.exam_cutoff_date", "inclusive": True},
        "assumptions": [
            "Theory and labs both require 75 percent separately.",
            "One session counts once regardless of duration; confirm locally.",
            "Medical and OD exceptions disabled until documented.",
        ],
    }
    pack = RulePack.model_validate(data)
    assert pack.thresholds.theory_pct == Decimal("75")
    assert pack.thresholds.lab_pct == Decimal("75")


def test_leave_plan_accepts_attendance_until_day_before_leave() -> None:
    """Allow attendance through the day immediately before leave starts."""
    attend_until = date(2026, 12, 1)
    plan = LeavePlan(**leave_plan_data(), attend_until_date=attend_until)
    assert plan.attend_until_date == attend_until


@pytest.mark.parametrize("attend_until", [date(2026, 12, 2), date(2026, 12, 3)])
def test_leave_plan_rejects_attendance_on_or_after_start(attend_until: date) -> None:
    """Reject inclusive attendance dates that overlap leave."""
    with pytest.raises(ValidationError, match="attend_until_date must be before start_date"):
        LeavePlan(**leave_plan_data(), attend_until_date=attend_until)


def test_estimate_requires_feasible_ranges() -> None:
    """Reject estimates with no feasible attendance pair."""
    with pytest.raises(ValidationError, match="no feasible pair"):
        AttendanceBucket(
            attended_range=PeriodRange(minimum=20, maximum=25),
            counted_range=PeriodRange(minimum=10, maximum=19),
        )
