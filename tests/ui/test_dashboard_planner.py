"""Cover the dashboard and leave planner through Streamlit's normal entry point."""

from datetime import date, timedelta
from decimal import Decimal
from html import unescape
from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from chhutti.engine.models import (
    AttendanceBucket,
    AttendanceRecord,
    AttendanceSnapshot,
    LeavePlan,
    PeriodRange,
    RecoveryResult,
)
from chhutti.ui import dashboard, setup
from chhutti.ui.dashboard import attendance_inputs

_APP = Path(__file__).resolve().parents[2] / "app.py"
_TODAY = date(2026, 12, 11)


@pytest.fixture(autouse=True)
def fixed_date(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(setup, "local_today", lambda: _TODAY)


def _click(app: AppTest, label: str) -> AppTest:
    return next(button for button in app.button if button.label == label).click().run()


def _date(app: AppTest, label: str, value: date) -> None:
    if label != "As of" and not any(widget.label == label for widget in app.date_input):
        app.radio(key="navigation").set_value("Plan leave").run()
    next(widget for widget in app.date_input if widget.label == label).set_value(value)


def _sample(label: str = "Try with sample data") -> AppTest:
    app = AppTest.from_file(str(_APP), default_timeout=20).run()
    app.radio(key="navigation").set_value("Setup").run()
    _click(app, label)
    next(
        widget for widget in app.checkbox if widget.label == "Use a different as-of date"
    ).check().run()
    _date(app, "As of", _TODAY)
    return app.run()


def test_dashboard_shows_the_verdict_action_and_readable_calculation() -> None:
    app = _sample()
    assert not app.exception
    assert app.radio(key="navigation").value == "Overview"
    assert "Overview" not in [heading.value for heading in app.header]
    lines = [item.value for item in app.markdown]
    assert any("Above the minimum" in line for line in lines)
    assert any("You can&#x27;t miss the next class" in line for line in lines)
    assert any("76.67%" in line and "75%" in line for line in lines)
    assert "You can't miss any class right now." not in lines
    assert any("Sample shown as of 11/12/2026" in item.value for item in app.caption)
    assert next(
        expander for expander in app.expander if expander.label == "Rules need confirmation"
    ).markdown
    math = next(
        item for item in app.expander if item.label == "Show the math for current attendance"
    )
    assert math.markdown[0].value == (
        "23 periods attended ÷ 30 periods counted × 100 · 23/30 ≈ 76.67%"
    )
    assert "must reach 75%" in math.markdown[1].value
    assert any("Exact margin · 0.5 periods" in item.value for item in math.markdown)
    assert math.table[0].value.columns.tolist() == ["Input", "Value"]
    assert "Upcoming classes" not in math.table[0].value["Input"].tolist()
    upcoming = next(
        item for item in math.expander if item.label == "Upcoming classes · 21 classes, 35 periods"
    )
    assert [item.value for item in upcoming.markdown[:3]] == [
        "14/12/2026 · Engineering Maths · 1 period",
        "15/12/2026 · Programming · 1 period",
        "17/12/2026 · Programming Lab · 3 periods",
    ]
    assert len(upcoming.markdown) == 21


def test_compliant_dashboard_ignores_recovery_failure_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    cutoff = state.semester.exam_cutoff_date
    state.snapshot = state.snapshot.model_copy(
        update={
            "as_of": cutoff,
            "buckets": [AttendanceBucket(attended_periods=90, counted_periods=100)],
        }
    )
    # Exercise the dashboard guard independently of the recovery engine fix.
    original = dashboard.recovery_date

    def failed_recovery(*args: Any, **kwargs: Any) -> RecoveryResult:
        return original(*args, **kwargs).model_copy(update={"status": "not before cutoff"})

    with monkeypatch.context() as patch:
        patch.setattr(dashboard, "recovery_date", failed_recovery)
        _date(app, "As of", cutoff + timedelta(days=1))
        app.run()
        assert not app.exception
        status = next(
            item.value for item in app.markdown if 'class="ch-card ch-status' in item.value
        )
        assert "above the minimum" in status.lower()
        assert "out of reach" not in status
    app.run()
    assert not app.exception
    status = next(item.value for item in app.markdown if 'class="ch-card ch-status' in item.value)
    assert "above the minimum" in status.lower()
    assert "out of reach" not in status
    assert any("Already passing" in item.value for item in app.markdown)


@pytest.mark.parametrize(
    ("attended", "counted", "threshold", "method", "eligibility"),
    [
        (752, 1000, "75.25", "exact", "752/1000 = 75.2%"),
        (74999, 100000, "75", "exact", "74999/100000 = 74.999%"),
        (23, 30, "76.67", "exact", "23/30 ≈ 76.667%"),
        (7524, 10000, "75.25", "half_up", "7524/10000 → 75.24%"),
    ],
)
def test_math_distinguishes_exact_eligibility_from_threshold(
    attended: int,
    counted: int,
    threshold: str,
    method: str,
    eligibility: str,
) -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    state.rule_pack = state.rule_pack.model_copy(
        update={
            "thresholds": state.rule_pack.thresholds.model_copy(
                update={"aggregate_pct": Decimal(threshold)}
            ),
            "rounding": state.rule_pack.rounding.model_copy(
                update={"display_digits": 0, "eligibility": method, "digits": 2}
            ),
        }
    )
    state.snapshot = state.snapshot.model_copy(
        update={"buckets": [AttendanceBucket(attended_periods=attended, counted_periods=counted)]}
    )
    app.run()
    assert not app.exception
    for title in ("current attendance", "attendance tile", "classes you can miss"):
        math = next(item for item in app.expander if item.label == f"Show the math for {title}")
        rows = math.table[0].value
        assert f"{threshold}%" in rows.loc[rows.Input == "Required percentage", "Value"].tolist()
        assert (
            eligibility
            in rows.loc[rows.Input == "Percentage used for eligibility", "Value"].tolist()
        )


def test_failing_lab_is_named_in_a_red_card_and_listed_first() -> None:
    app = _sample("Made-up per-subject college")
    assert not app.exception
    cards = [item.value for item in app.markdown if 'class="ch-card ch-subject ' in item.value]
    assert "Programming Lab" in cards[0]
    assert "Attendance · 60%" in cards[0]
    assert "ch-subject error" in cards[0]
    assert "Programming Lab is at 60%, below 75%." in cards[0]
    assert (
        "Short by about 2 classes; attend your next 6 Programming Lab classes to recover."
        in cards[0]
    )


def test_subjects_with_matching_names_keep_distinct_math_disclosures() -> None:
    app = _sample("Made-up per-subject college")
    subjects = app.session_state["setup_state"].timetable.subjects
    subjects[1] = subjects[1].model_copy(update={"name": subjects[0].name})
    app.run()
    assert not app.exception
    assert [item.label for item in app.expander].count("Show the math for Engineering Maths") == 2


def test_stanley_plan_shows_immediate_impact_cutoff_projection_and_recovery() -> None:
    app = _sample()
    initial = app.session_state["setup_state"]
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")

    assert not app.exception
    assert not app.error
    assert "Projected result" in [heading.value for heading in app.subheader]
    lines = [item.value for item in app.markdown]
    assert "21/12/2026 · Engineering Maths · 1 period" in lines
    assert "22/12/2026 · Programming · 1 period" in lines
    assert "24/12/2026 · Programming Lab · 3 periods" in lines
    assert any("Attendance · 70%" in line for line in lines)
    assert any("Attendance · 81.54%" in line for line in lines)
    assert "First recovery date · 07/01/2027" in lines
    fee_lines = [
        line for line in [*lines, *(item.value for item in app.warning)] if "₹2000" in line
    ]
    assert fee_lines == [
        "Below the normal 75%. Medical condonation may be possible: "
        "needs certificate, approval and ₹2000."
    ]
    recovery_math = next(
        item for item in app.expander if item.label == "Show the math for recovery"
    )
    recovery_classes = next(
        item
        for item in recovery_math.expander
        if item.label == "Classes counted toward recovery · 6 classes, 10 periods"
    )
    assert recovery_classes.markdown[-1].value == "07/01/2027 · Programming Lab · 3 periods"
    assert "You can take this leave, if you attend every class after it" in [
        item.value for item in app.success
    ]
    journey = [line for line in lines if '<section class="ch-card ch-tile' in line]
    assert (
        next(i for i, line in enumerate(journey) if "Today ·" in line)
        < next(i for i, line in enumerate(journey) if "Right after leave ·" in line)
        < next(i for i, line in enumerate(journey) if "Exam cutoff ·" in line)
    )
    assert app.session_state["setup_state"] == initial


def test_attend_until_absences_are_shown_separately() -> None:
    app = _sample()
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _date(app, "I’ll attend every class until (optional)", date(2026, 12, 15))
    _click(app, "Plan leave")

    assert not app.exception
    assert any("Include this date: you'll attend every class" in item.value for item in app.caption)
    assert "Absences before leave" in [heading.value for heading in app.subheader]
    assert "17/12/2026 · Programming Lab · 3 periods" in [item.value for item in app.markdown]


def test_approved_od_forecast_excludes_periods_and_surfaces_the_unconfirmed_cap() -> None:
    app = _sample()
    app.radio(key="navigation").set_value("Plan leave").run()
    next(widget for widget in app.radio if widget.label == "Leave type").set_value("OD").run()
    next(widget for widget in app.checkbox if widget.label == "Approved").check()
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")

    assert not app.exception
    assert any("Attendance · 80%" in item.value for item in app.markdown)
    assert "Safe skips · 0 until your OD is confirmed." in [item.value for item in app.markdown]
    assert "If OD is confirmed, the provisional allowance is 2 scheduled classes." in [
        item.value for item in app.markdown
    ]
    assert any("OD exclusions are provisional" in item.value for item in app.markdown)


def test_unsupported_od_shows_the_rule_warning_in_the_planner() -> None:
    app = _sample("Made-up per-subject college")
    app.radio(key="navigation").set_value("Plan leave").run()
    next(widget for widget in app.radio if widget.label == "Leave type").set_value("OD").run()
    assert "OD is not recognised by this rule pack." in [item.value for item in app.warning]
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")
    assert not app.exception
    assert "OD is not recognised by this rule pack." in [item.value for item in app.warning]


def test_dashboard_keeps_provisional_od_warning_and_trace() -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    day = date(2026, 12, 14)
    _, schedule = attendance_inputs(state, day)
    occurrence = next(item for item in schedule if item.date == day)
    state.records.append(
        AttendanceRecord(
            occurrence_id=occurrence.occurrence_id,
            date=day,
            subject_id=occurrence.subject_id,
            status="od",
            approved=True,
        )
    )
    _date(app, "As of", day)
    app.run()
    assert not app.exception
    assert any(
        "Safe skips · 0 until your OD is confirmed." in unescape(item.value)
        for item in app.markdown
    )
    math = next(
        item for item in app.expander if item.label == "Show the math for classes you can miss"
    )
    assert any(
        "If OD is confirmed, the provisional allowance is" in item.value for item in math.markdown
    )
    assert any("If OD is confirmed" in str(row) for row in math.table[0].value.to_dict("records"))


def test_missing_classes_use_worst_case_at_cutoff_until_attendance_is_recorded() -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    state.semester.exam_cutoff_date = date(2026, 12, 17)
    _date(app, "As of", date(2026, 12, 15))
    app.run()
    assert "Since your last update (10/12)" in [item.value for item in app.subheader]
    assert any(
        "71.88–78.13%" in item.value and "worst – best case" in item.value for item in app.markdown
    )
    assert any(
        "71.88% – 78.13%" in item.value and "Estimate · 2 unrecorded classes" in item.value
        for item in app.markdown
    )
    assert "Recovery" not in [heading.value for heading in app.subheader]
    assert state.records == []

    _date(app, "Leave start", date(2026, 12, 16))
    _date(app, "Leave end", date(2026, 12, 16))
    _click(app, "Plan leave")
    assert "This leave would leave you below 75% at the exam cutoff in the worst case." in [
        item.value for item in app.error
    ]
    app.radio(key="navigation").set_value("Overview").run()
    _click(app, "I attended all of these")
    assert not app.exception
    assert any("Attendance</span><strong>78.13%" in item.value for item in app.markdown)
    assert "Since your last update (10/12)" not in [item.value for item in app.subheader]
    app.radio(key="navigation").set_value("Plan leave").run()
    assert "You can take this leave, if you attend every class after it" in [
        item.value for item in app.success
    ]
    assert [
        (record.date.day, record.status) for record in app.session_state["setup_state"].records
    ] == [(14, "present"), (15, "present")]


def test_dashboard_warning_explains_the_unrecorded_class_scenarios() -> None:
    app = _sample()
    _date(app, "As of", date(2026, 12, 18))
    app.run()

    assert not app.exception
    text = "In the worst case (if you missed all 3 unrecorded classes), you'd be at 65.71%, "
    text += "below 75%. If you attended them, 80%. Medical condonation may be possible: "
    text += "needs certificate, approval and ₹2000."
    assert sum(text in unescape(item.value) for item in app.markdown) == 1


def test_dashboard_recovery_advice_uses_the_worst_case_for_a_range() -> None:
    app = _sample()
    _date(app, "As of", date(2026, 12, 18))
    app.run()

    assert not app.exception
    recovery_math = next(
        item for item in app.expander if item.label == "Show the math for recovery date tile"
    )
    assert any(
        "In the worst case, you're short by about 3 classes: "
        "attend your next 9 classes to recover. "
        "If you attended the unrecorded classes, update your attendance to see "
        "whether you already meet the threshold." in item.value
        for item in recovery_math.markdown
    )


def test_planner_shows_the_provisional_rule_note_immediately_after_the_verdict() -> None:
    app = _sample()
    note = "Rules need confirmation"
    assert [item.label for item in app.expander].count(note) == 1

    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")

    assert not app.exception
    assert [item.value for item in app.warning].count(note) == 1
    elements = [item.value for item in app.main if item.type in {"subheader", "success", "warning"}]
    verdict = elements.index("Projected result")
    assert elements[verdict : verdict + 3] == [
        "Projected result",
        "You can take this leave, if you attend every class after it",
        note,
    ]


def test_marking_one_class_missed_leaves_the_other_class_unresolved() -> None:
    app = _sample()
    _date(app, "As of", date(2026, 12, 15))
    app.run()
    _click(app, "I missed this")
    assert not app.exception
    assert any(
        "71.88–75%" in item.value and "worst – best case" in item.value for item in app.markdown
    )
    _click(app, "I attended all of these")
    assert any("Attendance</span><strong>75%" in item.value for item in app.markdown)
    assert [
        (record.date.day, record.status) for record in app.session_state["setup_state"].records
    ] == [(14, "absent"), (15, "present")]


def test_medical_certificate_checkbox_does_not_imply_condonation_approval() -> None:
    app = _sample()
    app.radio(key="navigation").set_value("Plan leave").run()
    next(widget for widget in app.radio if widget.label == "Leave type").set_value("Medical").run()
    next(
        widget
        for widget in app.checkbox
        if widget.label == "I have a medical certificate for these days"
    ).check()
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")
    assert not app.exception
    assert [item.value for item in app.warning if "₹2000" in item.value] == [
        "Below the normal 75%. Medical condonation may be possible: "
        "needs certificate, approval and ₹2000."
    ]


@pytest.mark.parametrize(
    ("start", "end", "until", "message"),
    [
        (date(2026, 12, 25), date(2026, 12, 21), None, "Leave end must be on or after"),
        (date(2026, 12, 10), date(2026, 12, 12), None, "Leave must start after the as-of date"),
        (date(2027, 1, 28), date(2027, 1, 30), None, "Leave extends past the exam cutoff"),
        (date(2026, 12, 21), date(2026, 12, 25), date(2026, 12, 21), "Attend-until overlaps"),
    ],
)
def test_invalid_leave_range_shows_an_error(
    start: date, end: date, until: date | None, message: str
) -> None:
    app = _sample()
    _date(app, "Leave start", start)
    _date(app, "Leave end", end)
    if until is not None:
        _date(app, "I’ll attend every class until (optional)", until)
    _click(app, "Plan leave")

    assert not app.exception
    assert any(message in item.value for item in app.error)
    assert "Projected result" not in [heading.value for heading in app.subheader]


def test_leave_cannot_overlap_a_plan_from_a_backup() -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    state.leave_plans = [
        LeavePlan(
            id="example-plan",
            start_date=date(2026, 12, 23),
            end_date=date(2026, 12, 24),
            leave_type="personal",
        )
    ]
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 23))
    _click(app, "Plan leave")

    assert not app.exception
    assert any("overlap a leave plan" in item.value for item in app.error)


def test_estimated_dashboard_labels_the_range_and_requests_confirmed_figures() -> None:
    app = _sample()
    state = app.session_state["setup_state"]
    state.snapshot = AttendanceSnapshot(
        as_of=state.snapshot.as_of,
        scope="aggregate",
        buckets=[
            AttendanceBucket(
                attended_range=PeriodRange(minimum=20, maximum=24),
                counted_range=PeriodRange(minimum=28, maximum=30),
            )
        ],
        quality="estimate",
        source="Synthetic estimate",
    )
    app.run()

    assert not app.exception
    lines = [item.value for item in app.markdown]
    assert any("66.67–85.71%" in line and "worst – best case" in line for line in lines)
    assert any(
        "In the worst case, you'd be at 66.67%, below 75%. The best-case estimate is 85.71%."
        in unescape(item.value)
        for item in app.markdown
    )
    assert any(
        "share my attended and total counted periods overall" in item.value for item in app.code
    )
