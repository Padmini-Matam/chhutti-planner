"""Sample dates are reproducible independently of the student's clock."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from chhutti.engine.calculate import calculate_dashboard
from chhutti.ui import setup
from chhutti.ui.dashboard import attendance_inputs

_APP = Path(__file__).resolve().parents[2] / "app.py"


@pytest.mark.parametrize("per_subject", [False, True])
def test_samples_are_exact_and_identical_months_later(
    monkeypatch: pytest.MonkeyPatch, per_subject: bool
) -> None:
    """Loading a demo later must not age either its data or its results."""
    results = []
    for real_today in (date(2026, 12, 11), date(2027, 7, 19)):
        monkeypatch.setattr(setup, "local_today", lambda current=real_today: current)
        app = AppTest.from_file(str(_APP), default_timeout=20).run()
        if per_subject:
            app.radio(key="navigation").set_value("Setup").run()
            label = "Made-up per-subject college"
        else:
            label = "Try a sample"
        next(button for button in app.button if button.label == label).click().run()
        assert not app.exception
        state = app.session_state["setup_state"]
        assert any(
            item.value == f"Sample shown as of {state.snapshot.as_of:%d/%m/%Y}"
            for item in app.caption
        )
        ledger, schedule = attendance_inputs(state, state.snapshot.as_of)
        result = calculate_dashboard(
            ledger,
            state.rule_pack,
            subjects=state.timetable.subjects,
            upcoming_occurrences=schedule,
            exam_cutoff_date=state.semester.exam_cutoff_date,
        )
        assert all(bucket.quality == "exact" for bucket in result.buckets)
        status = next(
            item.value for item in app.markdown if 'class="ch-card ch-status' in item.value
        )
        assert "Estimate" not in status
        if per_subject:
            cards = [
                item.value for item in app.markdown if 'class="ch-card ch-subject ' in item.value
            ]
            assert len(cards) == len(result.buckets)
            assert all("estimate" not in card.lower() for card in cards)
        else:
            assert f"{result.buckets[0].display_pct}%" in status
        results.append((state, result))
        app.radio(key="navigation").set_value("Plan leave").run()
        assert not app.exception
        start = next(widget.value for widget in app.date_input if widget.label == "Leave start")
        end = next(widget.value for widget in app.date_input if widget.label == "Leave end")
        assert state.snapshot.as_of < start <= end <= state.semester.exam_cutoff_date
    assert results[0] == results[1]


def test_sample_date_override_persists_across_navigation(monkeypatch: pytest.MonkeyPatch) -> None:
    """The explicit date choice survives leaving and returning to Overview."""
    monkeypatch.setattr(setup, "local_today", lambda: date(2027, 7, 19))
    app = AppTest.from_file(str(_APP), default_timeout=20).run()
    next(button for button in app.button if button.label == "Try a sample").click().run()
    next(item for item in app.checkbox if item.label == "Use a different as-of date").check().run()
    next(item for item in app.date_input if item.label == "As of").set_value(
        date(2026, 12, 15)
    ).run()
    assert app.session_state["evaluation_override"] == date(2026, 12, 15)
    app.radio(key="navigation").set_value("Plan leave").run()
    assert any(item.value == "Sample shown as of 15/12/2026" for item in app.caption)
    app.radio(key="navigation").set_value("Overview").run()
    assert next(item.value for item in app.date_input if item.label == "As of") == date(
        2026, 12, 15
    )
    assert not app.exception


def test_reset_sample_semester_clears_sample_date_and_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    today = date(2026, 12, 21)
    monkeypatch.setattr(setup, "local_today", lambda: today)
    app = AppTest.from_file(str(_APP), default_timeout=20).run()
    next(button for button in app.button if button.label == "Try a sample").click().run()
    next(item for item in app.checkbox if item.label == "Use a different as-of date").check().run()
    next(item for item in app.date_input if item.label == "As of").set_value(
        date(2026, 12, 15)
    ).run()
    before = app.session_state["setup_state"]
    app.radio(key="navigation").set_value("Setup").run()
    app.radio(key="setup_step").set_value("Semester").run()
    next(item for item in app.date_input if item.label == "Start date").set_value(
        before.semester.start_date + timedelta(days=1)
    )
    next(item for item in app.checkbox if item.label == "Reset my attendance").check()
    next(button for button in app.button if button.label == "Save semester").click().run()
    assert not app.exception
    assert app.session_state["setup_state"].semester.id == before.semester.id
    assert "sample_semester_id" not in app.session_state
    assert "evaluation_override" not in app.session_state
    app.radio(key="navigation").set_value("Overview").run()
    assert any(f"As of {today:%d/%m/%Y}" in item.value for item in app.caption)
    assert not any("Sample shown" in item.value for item in app.caption)


def test_personal_snapshot_replaces_sample_date(monkeypatch: pytest.MonkeyPatch) -> None:
    today = date(2026, 12, 21)
    monkeypatch.setattr(setup, "local_today", lambda: today)
    app = AppTest.from_file(str(_APP), default_timeout=20).run()
    next(button for button in app.button if button.label == "Try a sample").click().run()
    next(item for item in app.checkbox if item.label == "Use a different as-of date").check().run()
    app.radio(key="navigation").set_value("Setup").run()
    app.radio(key="setup_step").set_value("Starting attendance").run()
    next(item for item in app.date_input if item.label == "Attendance as of").set_value(
        date(2026, 12, 15)
    )
    next(item for item in app.number_input if item.label == "Attended").set_value(25)
    next(
        button for button in app.button if button.label == "Save attendance snapshot"
    ).click().run()
    assert not app.exception
    assert "sample_semester_id" not in app.session_state
    assert "evaluation_override" not in app.session_state
    app.radio(key="navigation").set_value("Overview").run()
    assert any(f"As of {today:%d/%m/%Y}" in item.value for item in app.caption)
    status = next(item.value for item in app.markdown if 'class="ch-card ch-status' in item.value)
    assert "Estimate" in status
