"""Exercise the Streamlit setup flow against the real models and adapters."""

from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button

from chhutti.adapters.json_files import export_backup
from chhutti.adapters.timetable_share import export_timetable
from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.rules import unverified_items
from chhutti.samples import stanley_sample

_PROJECT = Path(__file__).resolve().parents[2]


def _app() -> AppTest:
    return AppTest.from_file(str(_PROJECT / "app.py"), default_timeout=20).run()


def _button(app: AppTest, label: str) -> Button:
    return next(button for button in app.button if button.label == label)


def _sample_app() -> AppTest:
    app = _app()
    _button(app, "Try with sample data").click().run()
    return app


def test_setup_app_starts_without_errors() -> None:
    app = _app()

    assert not app.exception
    assert not app.error
    assert [header.value for header in app.header] == [
        "1. Rules",
        "2. Semester",
        "3. Timetable",
        "4. Starting attendance",
        "5. Cancellations",
    ]


def test_sample_loads_into_only_the_current_session() -> None:
    app = _sample_app()

    assert not app.exception
    assert "Made-up Stanley semester" in [item.value for item in app.text]
    state = app.session_state["setup_state"]
    assert state.rule_pack.id == "stanley-ou-2023"
    assert state.timetable.slots
    assert state.snapshot.quality == "exact"
    assert "setup_state" not in _app().session_state


@pytest.mark.parametrize(
    ("label", "preset"),
    [("Stanley 2023–24", "stanley-ou-2023"), ("Per-subject example", "per-subject-example")],
)
def test_selecting_preset_shows_every_unverified_item(label: str, preset: str) -> None:
    app = _app()
    app.selectbox[0].select(label).run()
    expected = unverified_items(load_rule_pack(_PROJECT / "rule_packs" / f"{preset}.yaml"))

    assert not app.exception
    assert "Not yet confirmed" in [heading.value for heading in app.subheader]
    assert {f"• {item}" for item in expected} <= {item.value for item in app.text}


def test_timetable_for_new_semester_requires_reset_confirmation() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    shared_state = stanley_sample(before.rule_pack, before.semester.end_date + timedelta(days=90))
    share = export_timetable(shared_state, semester_id="next-semester")
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Import a class timetable"
    ).run()
    upload = next(item for item in app.file_uploader if item.label.startswith("Import a"))
    upload.upload("class.chhutti-timetable.json", share, "application/json").run()

    assert not app.exception
    assert "Timetable preview" in [item.value for item in app.markdown]
    assert _button(app, "Apply timetable").proto.disabled
    assert app.session_state["setup_state"] == before

    app.checkbox[0].check().run()
    assert not _button(app, "Apply timetable").proto.disabled
    _button(app, "Apply timetable").click().run()

    assert not app.exception
    after = app.session_state["setup_state"]
    assert after.semester.id == "next-semester"
    assert after.snapshot.quality == "unknown"
    assert after.snapshot.as_of == shared_state.semester.start_date


def test_invalid_snapshot_leaves_saved_state_intact() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    app.number_input[0].set_value(40)
    app.number_input[1].set_value(30)
    _button(app, "Save attendance snapshot").click().run()

    assert not app.exception
    assert "Attended cannot be greater than total counted." in [item.value for item in app.error]
    assert app.session_state["setup_state"] == before


def test_custom_rules_and_manual_lab_row_use_the_configured_default() -> None:
    app = _app()
    app.selectbox[0].select("My college's rules").run()
    app.text_input[0].set_value("76.25")
    app.number_input[0].set_value(4)
    _button(app, "Use my college's rules").click().run()
    for widget, value in zip(
        app.date_input, [date(2026, 7, 1), date(2026, 12, 31), date(2026, 12, 15)], strict=True
    ):
        widget.set_value(value)
    _button(app, "Save semester").click().run()
    # AppTest does not expose editable cells, so supply the table widget's edit state.
    editor_key = f"timetable_{app.session_state['generation_timetable']}_editor"
    app.session_state[editor_key] = {
        "edited_rows": {},
        "deleted_rows": [],
        "added_rows": [
            {
                "Subject": "Physics Lab",
                "Kind": "lab",
                "Weekday": "Monday",
                "Start time": "10:00",
                "End time": "13:00",
            }
        ],
    }
    _button(app, "Save timetable").click().run()

    assert not app.exception
    assert not app.error
    state = app.session_state["setup_state"]
    assert state.rule_pack.thresholds.aggregate_pct == Decimal("76.25")
    assert state.timetable.subjects[0].name == "Physics Lab"
    assert state.timetable.slots[0].periods == 4
    assert state.timetable.slots[0].start_time == time(10)


def test_per_subject_estimate_then_unknown_snapshot_can_be_saved() -> None:
    app = _sample_app()
    app.selectbox[0].select("Per-subject example").run()
    _button(app, "Use these rules").click().run()
    next(item for item in app.radio if item.label.startswith("What do you know")).set_value(
        "Roughly"
    ).run()
    app.date_input[3].set_value(app.date_input[3].value + timedelta(days=1)).run()
    new_date = app.date_input[3].value
    assert f"as of {new_date.isoformat()}" in app.code[0].value

    for widget, value in zip(app.number_input, [6, 8, 8, 10] * 3, strict=True):
        widget.set_value(value)
    _button(app, "Save attendance snapshot").click().run()

    assert not app.exception
    state = app.session_state["setup_state"]
    assert state.snapshot.as_of == new_date
    assert state.snapshot.quality == "estimate"
    assert state.snapshot.scope == "per_subject"
    assert {bucket.subject_id for bucket in state.snapshot.buckets} == {
        subject.id for subject in state.timetable.subjects
    }

    next(item for item in app.radio if item.label.startswith("What do you know")).set_value(
        "I don't know"
    ).run()
    assert "including approved OD exclusions?" in app.code[0].value
    _button(app, "Save attendance snapshot").click().run()
    assert app.session_state["setup_state"].snapshot.quality == "unknown"


def test_cancellation_survives_backup_and_can_be_unmarked() -> None:
    app = _sample_app()
    _button(app, "Mark as cancelled").click().run()
    cancelled = app.session_state["setup_state"]
    assert cancelled.records[0].status == "cancelled"

    restored = _app()
    restored.file_uploader[0].upload("my.chhutti-backup.json", export_backup(cancelled)).run()
    _button(restored, "Restore backup").click().run()
    assert not restored.exception
    assert restored.session_state["setup_state"] == cancelled

    _button(restored, "Unmark cancellation").click().run()
    assert not restored.exception
    assert restored.session_state["setup_state"].records == []
