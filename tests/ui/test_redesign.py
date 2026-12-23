"""Exercise redesign states with synthetic attendance and real engine results."""

from datetime import date
from decimal import Decimal
from html import unescape
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.models import AttendanceBucket, AttendanceSnapshot, PeriodRange
from chhutti.samples import per_subject_sample, stanley_sample
from chhutti.ui import dashboard, planner, setup

ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2026, 12, 11)


@pytest.mark.parametrize("scope", ["aggregate", "per_subject"])
@pytest.mark.parametrize(
    ("display", "attended", "counted"),
    [
        ("Safe", 9, 10),
        ("Close to the line", 76, 100),
        ("Condonation band", 7, 10),
        ("Below minimum", 6, 10),
        ("Can't recover", 0, 100),
        ("Estimate", 0, 0),
        ("Not enough information", 0, 0),
    ],
)
def test_overview_display_states(
    monkeypatch: pytest.MonkeyPatch, scope: str, display: str, attended: int, counted: int
) -> None:
    """Every state is reached through the engine in both rule scopes."""
    monkeypatch.setattr(setup, "local_today", lambda: TODAY)
    aggregate = load_rule_pack(ROOT / "rule_packs" / "stanley-ou-2023.yaml")
    if scope == "aggregate":
        state = stanley_sample(aggregate, TODAY)
        ids = [None]
    else:
        rules = load_rule_pack(ROOT / "rule_packs" / "per-subject-example.yaml")
        rules = rules.model_copy(update={"condonation": aggregate.condonation})
        state = per_subject_sample(rules, TODAY)
        ids = [subject.id for subject in state.timetable.subjects]
    buckets = []
    for index, subject_id in enumerate(ids):
        if (
            index
            and scope == "per_subject"
            and display not in {"Estimate", "Not enough information"}
        ):
            buckets.append(
                AttendanceBucket(subject_id=subject_id, attended_periods=9, counted_periods=10)
            )
        elif display == "Not enough information":
            buckets.append(AttendanceBucket(subject_id=subject_id))
        elif display == "Estimate":
            buckets.append(
                AttendanceBucket(
                    subject_id=subject_id,
                    attended_range=PeriodRange(minimum=7, maximum=9),
                    counted_range=PeriodRange(minimum=10, maximum=10),
                )
            )
        else:
            buckets.append(
                AttendanceBucket(
                    subject_id=subject_id, attended_periods=attended, counted_periods=counted
                )
            )
    quality = (
        "unknown"
        if display == "Not enough information"
        else ("estimate" if display == "Estimate" else "exact")
    )
    state.snapshot = AttendanceSnapshot(
        as_of=TODAY, scope=scope, buckets=buckets, quality=quality, source="Synthetic"
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.session_state["setup_state"] = state
    app.session_state["navigation"] = "Overview"
    app.session_state["route"] = "Overview"
    app.run()
    assert not app.exception
    assert any(display in unescape(item.value) for item in app.markdown)
    assert any(item.label.startswith("Show the math for") for item in app.expander)
    if scope == "per_subject":
        assert not any("Overall attendance" in item.value for item in app.markdown)
    if quality != "exact":
        assert not any(">Safe</span>" in item.value for item in app.markdown)


def test_subject_name_is_escaped(monkeypatch: pytest.MonkeyPatch) -> None:
    """Student-supplied subject names cannot inject markup into cards."""
    monkeypatch.setattr(setup, "local_today", lambda: TODAY)
    rules = load_rule_pack(ROOT / "rule_packs" / "per-subject-example.yaml")
    state = per_subject_sample(rules, TODAY)
    image = "![x](https://example.com/x.png)"
    state.timetable.subjects[0].name = "<script>alert('x')</script>\n\n" + image
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.session_state["setup_state"] = state
    app.session_state["navigation"] = "Overview"
    app.session_state["route"] = "Overview"
    app.run()
    assert not app.exception
    cards = [item.value for item in app.markdown if '<section class="ch-card' in item.value]
    assert any("&lt;script&gt;" in item for item in cards)
    assert all("<script>" not in item for item in cards)
    assert all(image not in item.value for item in app.markdown)
    assert all(image not in item.label for item in app.expander)
    assert any("&#91;x&#93;" in item for item in cards)


def test_missing_post_leave_and_recovery_are_not_replaced(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unavailable results remain unavailable rather than borrowing the forecast."""
    monkeypatch.setattr(setup, "local_today", lambda: TODAY)
    rules = load_rule_pack(ROOT / "rule_packs" / "stanley-ou-2023.yaml")
    state = stanley_sample(rules, TODAY)
    simulate = planner.simulate_leave

    def missing(*args: object, **kwargs: object) -> object:
        result = simulate(*args, **kwargs)
        return result.model_copy(update={"post_leave": None, "recovery": None})

    monkeypatch.setattr(planner, "simulate_leave", missing)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.session_state["setup_state"] = state
    app.session_state["navigation"] = "Plan leave"
    app.session_state["route"] = "Plan leave"
    app.run()
    next(item for item in app.date_input if item.label == "Leave start").set_value(
        date(2026, 12, 21)
    )
    next(item for item in app.date_input if item.label == "Leave end").set_value(date(2026, 12, 25))
    next(item for item in app.button if item.label == "Plan leave").click().run()
    assert not app.exception
    cards = [item.value for item in app.markdown if '<section class="ch-card' in item.value]
    post = next(item for item in cards if "Right after leave" in item)
    assert "Unknown / unavailable" in post
    assert "Attendance ·" not in post
    assert any("Recovery unavailable" in item.value for item in app.markdown)
    assert any("Exam cutoff" in item and "Attendance ·" in item for item in cards)


@pytest.mark.parametrize("page", ["Overview", "Plan leave"])
def test_fresh_session_and_empty_page_actions(page: str) -> None:
    """A fresh session starts at Welcome and empty pages offer working routes."""
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception
    assert app.session_state["route"] == "Welcome"
    assert any("Can I take leave without falling short?" in item.value for item in app.markdown)
    assert not any(item.label == "Check a different date" for item in app.expander)
    app.radio(key="navigation").set_value(page).run()
    assert not app.exception
    assert {"Set up my semester", "Try a sample"} <= {item.label for item in app.button}
    assert not any(item.label == "Check a different date" for item in app.expander)
    next(item for item in app.button if item.label == "Set up my semester").click().run()
    assert app.session_state["route"] == "Setup"
    assert "1. Rules" in [item.value for item in app.header]


def test_empty_page_loads_sample_into_overview(monkeypatch: pytest.MonkeyPatch) -> None:
    """The empty-state sample button uses the existing synthetic sample flow."""
    monkeypatch.setattr(setup, "local_today", lambda: TODAY)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.radio(key="navigation").set_value("Overview").run()
    next(item for item in app.button if item.label == "Try a sample").click().run()
    assert not app.exception
    assert app.session_state["route"] == "Overview"
    assert app.session_state["setup_state"].semester.id == "sample-stanley"
    assert any(item.label == "Check a different date" for item in app.expander)
    other = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert other.session_state["route"] == "Welcome"
    assert "setup_state" not in other.session_state


def test_zero_skip_explains_the_traced_next_lab(monkeypatch: pytest.MonkeyPatch) -> None:
    """The zero-skip headline uses the actual upcoming occurrence, not a guessed weight."""
    today = date(2026, 12, 16)
    monkeypatch.setattr(setup, "local_today", lambda: today)
    rules = load_rule_pack(ROOT / "rule_packs" / "stanley-ou-2023.yaml")
    state = stanley_sample(rules, TODAY)
    state.snapshot = state.snapshot.model_copy(update={"as_of": today})
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    app.session_state["setup_state"] = state
    app.session_state["navigation"] = "Overview"
    app.session_state["route"] = "Overview"
    app.run()
    assert not app.exception
    status = next(item.value for item in app.markdown if 'class="ch-card ch-status' in item.value)
    assert "Above the minimum" in status
    assert "You can&#x27;t miss the next class" in status
    assert "next class is 3 periods" in status
    assert 'stroke-dasharray="0 75 1 100"' in status
    assert "77%" not in status
    assert any(item.label == "Show the math for classes you can miss" for item in app.expander)


def test_trace_rows_label_round_and_pluralize_inputs() -> None:
    """Trace formatting distinguishes class weights, buffers, percentages and recovery."""
    theory = dict(dashboard._input_rows({"w": 1}, {}, "periods", metric="margin_theory_classes"))
    lab = dict(dashboard._input_rows({"w": 3}, {}, "periods", metric="margin_lab_classes"))
    assert theory["Periods per theory class"] == "1"
    assert lab["Periods per lab class"] == "3"
    rows = dict(
        dashboard._input_rows(
            {
                "threshold_pct": Decimal("77"),
                "eligibility_pct": Decimal("66.6666666667"),
                "A": 2,
                "T": 3,
                "status": "found",
            },
            {},
            "periods",
            metric="buffer_safe_skip_periods",
            rules=load_rule_pack(ROOT / "rule_packs" / "stanley-ou-2023.yaml"),
            thresholds=(Decimal("77"),),
        )
    )
    assert rows["Required percentage with safety buffer"] == "77%"
    assert rows["Percentage used for eligibility"] == "2/3 ≈ 66.67%"
    assert rows["Attended total (A)"] == "2 periods"
    assert rows["Recovery outcome"] == "Recovery date found"
