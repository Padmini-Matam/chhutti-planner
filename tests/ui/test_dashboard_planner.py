"""Cover the dashboard and leave planner through Streamlit's normal entry point."""

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, LeavePlan, PeriodRange

_APP = Path(__file__).resolve().parents[2] / "app.py"
_TODAY = date(2026, 12, 11)


def _click(app: AppTest, label: str) -> AppTest:
    return next(button for button in app.button if button.label == label).click().run()


def _date(app: AppTest, label: str, value: date) -> None:
    next(widget for widget in app.date_input if widget.label == label).set_value(value)


def _sample(label: str = "Try with sample data") -> AppTest:
    app = AppTest.from_file(str(_APP), default_timeout=20).run()
    next(widget for widget in app.checkbox if widget.label == "Use a demo as-of date").check().run()
    _date(app, "As of", _TODAY)
    return _click(app, label)


@pytest.mark.parametrize(
    ("sample", "status", "percentage"),
    [
        ("Try with sample data", "Close to the line", "76.67%"),
        ("Made-up per-subject college", "Below minimum · Programming Lab", "60%"),
    ],
)
def test_dashboard_for_both_samples(sample: str, status: str, percentage: str) -> None:
    app = _sample(sample)
    assert not app.exception
    assert "Dashboard" in [heading.value for heading in app.header]
    assert status in [item.value for item in [*app.warning, *app.error]]
    assert f"Attendance · {percentage}" in [item.value for item in app.markdown]
    assert any("Not yet confirmed" in item.value for item in app.caption)
    assert any("As of 11/12/2026" in item.value for item in app.caption)
    assert any(
        "100 * A / T" in item.value
        for expander in app.expander
        if expander.label == "Show the math"
        for item in expander.markdown
    )
    if sample == "Try with sample data":
        assert "Margin · 0.5 periods (≈ 0.5 theory classes / 0.17 labs)" in [
            item.value for item in app.markdown
        ]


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
    assert "Attendance · 70%" in lines
    assert "First recovery date · 07/01/2027" in lines
    assert "Overall attendance · 8 periods" in lines
    assert any("₹2000 fee, needs approval" in item.value for item in app.warning)
    assert "At the exam cutoff · Safe" in [item.value for item in app.success]
    assert app.session_state["setup_state"] == initial


def test_attend_until_absences_are_shown_separately() -> None:
    app = _sample()
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _date(app, "I’ll attend every class until (optional)", date(2026, 12, 15))
    _click(app, "Plan leave")

    assert not app.exception
    assert "At the end of leave · Below minimum" in [item.value for item in app.error]
    assert "Absences before leave" in [heading.value for heading in app.subheader]
    assert "17/12/2026 · Programming Lab · 3 periods" in [item.value for item in app.markdown]


def test_approved_od_forecast_excludes_periods_and_surfaces_the_unconfirmed_cap() -> None:
    app = _sample()
    next(widget for widget in app.selectbox if widget.label == "Leave type").select("OD").run()
    next(widget for widget in app.checkbox if widget.label == "Approved").check()
    _date(app, "Leave start", date(2026, 12, 21))
    _date(app, "Leave end", date(2026, 12, 25))
    _click(app, "Plan leave")

    assert not app.exception
    assert "Attendance · 80%" in [item.value for item in app.markdown]
    assert "At the end of leave · Not enough information" in [item.value for item in app.info]
    assert any("OD exclusions are provisional" in item.value for item in app.caption)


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
    assert "Attendance estimate · 66.67% (worst case) to 85.71% (best case)" in lines
    assert any("share my attended and total counted periods overall" in line for line in lines)
