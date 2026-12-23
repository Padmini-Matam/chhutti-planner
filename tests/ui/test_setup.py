"""Exercise the Streamlit setup flow against the real models and adapters."""

import json
from datetime import UTC, date, datetime, time, timedelta, tzinfo
from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button, Checkbox, DateInput, Selectbox

from chhutti.adapters.json_files import BackupState, export_backup, import_backup
from chhutti.adapters.timetable_share import export_timetable, preview_timetable
from chhutti.adapters.timetable_upload import COLUMNS, timetable_template
from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.models import AttendanceBucket, AttendanceRecord, AttendanceSnapshot
from chhutti.engine.rules import unverified_items
from chhutti.engine.schedule import expand_schedule
from chhutti.samples import stanley_sample
from chhutti.ui import setup
from chhutti.ui._session import empty_state

_PROJECT = Path(__file__).resolve().parents[2]
_TODAY = date(2026, 12, 11)


@pytest.fixture(autouse=True)
def fixed_setup_date(monkeypatch: pytest.MonkeyPatch) -> None:
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> datetime:
            return datetime.combine(_TODAY, time(12), tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(setup, "datetime", FixedDateTime)


def _app() -> AppTest:
    app = AppTest.from_file(str(_PROJECT / "app.py"), default_timeout=20).run()
    return app.radio(key="navigation").set_value("Setup").run()


def _button(app: AppTest, label: str) -> Button:
    return next(button for button in app.button if button.label == label)


def _checkbox(app: AppTest, label: str) -> Checkbox:
    return next(checkbox for checkbox in app.checkbox if checkbox.label == label)


def _date_input(app: AppTest, label: str) -> DateInput:
    return next(widget for widget in app.date_input if widget.label == label)


def _selectbox(app: AppTest, label: str) -> Selectbox:
    return next(widget for widget in app.selectbox if widget.label == label)


def _sample_app() -> AppTest:
    app = _app()
    _button(app, "Try with sample data").click().run()
    return app.radio(key="navigation").set_value("Setup").run()


def _step(app: AppTest, step: str) -> AppTest:
    return app.radio(key="setup_step").set_value(step).run()


def _restore(app: AppTest, state: BackupState) -> None:
    _step(app, "Backup")
    upload = next(widget for widget in app.file_uploader if widget.label == "Load my backup")
    upload.upload("my.chhutti-backup.json", export_backup(state)).run()
    _button(app, "Restore backup").click().run()


def _snapshot_quality(app: AppTest, label: str) -> None:
    _step(app, "Starting attendance")
    next(item for item in app.radio if item.label.startswith("What do you know")).set_value(
        label
    ).run()


def test_setup_app_starts_without_errors() -> None:
    app = _app()

    assert not app.exception
    assert not app.error
    notice = (
        "Nothing is saved on the server. To continue later, download your backup and load it "
        "next time. You can change anything in Setup at any time."
    )
    assert any(
        notice in item.value and "No name or account needed" in item.value for item in app.caption
    )
    assert any(
        notice in item.value and "No name or account needed" in item.value for item in app.markdown
    )
    assert [header.value for header in app.header] == ["Setup", "1. Rules"]


def test_setup_steps_next_back_and_done() -> None:
    app = _app()
    steps = ["Rules", "Semester", "Timetable", "Starting attendance", "Cancellations", "Backup"]
    assert _button(app, "Back").proto.disabled
    for index, step in enumerate(steps):
        assert app.radio(key="setup_step").value == step
        assert f"{index + 1}. {step}" in [item.value for item in app.header]
        assert all(
            f"✓ {previous}" in app.radio(key="setup_step").options for previous in steps[:index]
        )
        if step == "Semester":
            for widget, value in zip(
                app.date_input,
                [
                    _TODAY - timedelta(days=30),
                    _TODAY + timedelta(days=30),
                    _TODAY + timedelta(days=25),
                ],
                strict=True,
            ):
                widget.set_value(value)
        elif step == "Timetable":
            next(widget for widget in app.text_input if widget.label == "Subject").set_value(
                "Maths"
            )
            for widget, value in zip(app.time_input, [time(9), time(10)], strict=True):
                widget.set_value(value)
        if index < len(steps) - 1:
            _button(app, "Next").click().run()
        assert not app.exception
    for step in reversed(steps[:-1]):
        _button(app, "Back").click().run()
        assert app.radio(key="setup_step").value == step
        assert not app.exception
    _step(app, "Backup")
    _button(app, "Done").click().run()
    assert app.session_state["route"] == "Overview"


def test_timetable_choice_and_welcome_copy() -> None:
    app = AppTest.from_file(str(_PROJECT / "app.py"), default_timeout=20).run()
    welcome = " ".join(item.value for item in app.markdown)
    assert "Works with your college's own rules" in welcome
    assert "choose My college's rules" in welcome
    assert "Set up once per class — classmates can import your timetable." in welcome
    assert "No name or account needed" in welcome
    _button(app, "Set up my semester").click().run()
    _step(app, "Timetable")
    text = " ".join(item.value for item in app.markdown)
    assert "Has a classmate already set up your class timetable? Import it" in text
    assert "Set it up once and share it with your class" in text
    method = next(item for item in app.radio if item.label == "Timetable setup")
    method.set_value("Import a class timetable").run()
    assert any(item.label == "Import a .chhutti-timetable.json file" for item in app.file_uploader)
    method.set_value("Upload Excel or CSV").run()
    assert {"Download template (.xlsx)", "Download template (.csv)"} <= {
        item.label for item in app.download_button
    }
    assert not app.exception
    _step(app, "Backup")
    assert any(item.label == "Download my backup" for item in app.download_button)
    assert any(item.label == "Load my backup" for item in app.file_uploader)


def test_incomplete_custom_rules_block_next_and_step_jumps() -> None:
    app = _app()
    _selectbox(app, "College rules").select("My college's rules").run()
    app.text_input[0].set_value("invalid")
    _button(app, "Next").click().run()
    assert app.radio(key="setup_step").value == "Rules"
    assert app.error
    assert "✓ Rules" not in app.radio(key="setup_step").options
    _step(app, "Timetable")
    assert app.radio(key="setup_step").value == "Rules"
    assert any("Discard unsaved changes?" in item.value for item in app.warning)
    _button(app, "Keep editing").click().run()
    assert _selectbox(app, "College rules").value == "My college's rules"
    assert app.text_input[0].value == "invalid"
    assert not app.exception


def test_next_saves_custom_rules_and_retains_them_on_back() -> None:
    app = _app()
    _selectbox(app, "College rules").select("My college's rules").run()
    app.text_input[0].set_value("82.5")
    app.number_input[0].set_value(5)
    _button(app, "Next").click().run()

    assert app.radio(key="setup_step").value == "Semester"
    assert app.session_state["setup_draft_rule"].thresholds.aggregate_pct == Decimal("82.5")
    assert app.session_state["setup_draft_rule"].counting.default_lab_periods == 5
    assert "✓ Rules" in app.radio(key="setup_step").options
    _button(app, "Back").click().run()
    assert app.text_input[0].value == "82.5"
    assert app.number_input[0].value == 5


def test_invalid_semester_blocks_next_and_navigation_requires_discard() -> None:
    app = _app()
    _button(app, "Next").click().run()
    dates = [date(2026, 7, 1), date(2026, 12, 31), date(2026, 12, 15)]
    for widget, value in zip(app.date_input, dates, strict=True):
        widget.set_value(value)
    app.text_area[0].set_value("invalid holiday")
    _button(app, "Next").click().run()

    assert app.radio(key="setup_step").value == "Semester"
    assert app.error
    assert "✓ Semester" not in app.radio(key="setup_step").options
    assert "setup_state" not in app.session_state
    _button(app, "Back").click().run()
    assert app.radio(key="setup_step").value == "Semester"
    assert any("Discard unsaved changes?" in item.value for item in app.warning)
    _button(app, "Keep editing").click().run()
    assert [widget.value for widget in app.date_input] == dates
    assert app.text_area[0].value == "invalid holiday"
    _step(app, "Backup")
    assert app.radio(key="setup_step").value == "Semester"
    _button(app, "Discard unsaved changes").click().run()
    assert app.radio(key="setup_step").value == "Backup"
    _step(app, "Semester")
    assert all(widget.value is None for widget in app.date_input)


def test_next_saves_attendance_before_overview_can_use_it() -> None:
    app = _sample_app()
    _step(app, "Starting attendance")
    before = app.session_state["setup_state"]
    next(widget for widget in app.number_input if widget.label == "Attended").set_value(12)
    next(widget for widget in app.number_input if widget.label == "Total counted").set_value(30)
    _button(app, "Next").click().run()

    assert app.radio(key="setup_step").value == "Cancellations"
    assert "✓ Starting attendance" in app.radio(key="setup_step").options
    saved = app.session_state["setup_state"].snapshot
    assert saved != before.snapshot
    assert saved.buckets[0].attended_periods == 12
    assert saved.buckets[0].counted_periods == 30
    _button(app, "Back").click().run()
    next(widget for widget in app.number_input if widget.label == "Attended").set_value(10)
    app.radio(key="navigation").set_value("Overview").run()
    assert app.session_state["route"] == "Setup"
    assert "✓ Starting attendance" not in app.radio(key="setup_step").options
    assert any("Discard unsaved changes?" in item.value for item in app.warning)
    assert app.session_state["setup_state"].snapshot == saved
    _button(app, "Keep editing").click().run()
    _button(app, "Next").click().run()
    assert app.session_state["setup_state"].snapshot.buckets[0].attended_periods == 10


def test_next_rejects_invalid_attendance_and_preserves_pending_values() -> None:
    app = _sample_app()
    _step(app, "Starting attendance")
    before = app.session_state["setup_state"]
    attended = next(widget for widget in app.number_input if widget.label == "Attended")
    attended.set_value(100)
    _button(app, "Next").click().run()

    assert app.radio(key="setup_step").value == "Starting attendance"
    assert any("Attended cannot be greater" in item.value for item in app.error)
    assert app.session_state["setup_state"] == before
    _step(app, "Backup")
    assert app.radio(key="setup_step").value == "Starting attendance"
    _button(app, "Keep editing").click().run()
    assert next(widget for widget in app.number_input if widget.label == "Attended").value == 100


def test_next_applies_import_and_requires_semester_reset() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    shared_state = stanley_sample(before.rule_pack, _TODAY + timedelta(days=90))
    share = export_timetable(shared_state, semester_id="new-semester")
    _step(app, "Timetable")
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Import a class timetable"
    ).run()
    app.file_uploader[0].upload("class.chhutti-timetable.json", share).run()
    _button(app, "Next").click().run()
    assert app.radio(key="setup_step").value == "Timetable"
    assert app.error
    assert app.session_state["setup_state"] == before
    _checkbox(app, "Reset my attendance").check().run()
    _button(app, "Next").click().run()
    assert app.radio(key="setup_step").value == "Timetable"
    assert app.session_state["setup_state"] == before
    _checkbox(app, "Replace my existing timetable").check().run()
    _button(app, "Next").click().run()
    assert app.radio(key="setup_step").value == "Starting attendance"
    assert "✓ Timetable" in app.radio(key="setup_step").options
    assert app.session_state["setup_state"].semester.id == "new-semester"
    assert app.session_state["setup_state"].snapshot.quality == "unknown"


def test_next_saves_edited_timetable_rows() -> None:
    app = _sample_app()
    _step(app, "Timetable")
    generation = app.session_state["generation_timetable"]
    app.session_state[f"timetable_{generation}_editor"] = {
        "edited_rows": {"0": {"Subject": "New subject"}},
        "deleted_rows": [],
        "added_rows": [],
    }
    _button(app, "Next").click().run()
    assert app.radio(key="setup_step").value == "Starting attendance"
    assert "✓ Timetable" in app.radio(key="setup_step").options
    assert "New subject" in [
        item.name for item in app.session_state["setup_state"].timetable.subjects
    ]


def test_done_requires_discard_or_explicit_restore_of_pending_backup() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _step(app, "Backup")
    app.file_uploader[0].upload("my.chhutti-backup.json", export_backup(before)).run()
    _button(app, "Done").click().run()

    assert app.session_state["route"] == "Setup"
    assert app.radio(key="setup_step").value == "Backup"
    assert any("Discard unsaved changes?" in item.value for item in app.warning)
    assert app.session_state["setup_state"] == before
    _button(app, "Discard unsaved changes").click().run()
    assert app.session_state["route"] == "Overview"
    assert app.session_state["setup_state"] == before


def test_sample_loads_into_only_the_current_session() -> None:
    app = _sample_app()

    assert not app.exception
    assert "Made-up Stanley semester" in [item.value for item in app.text]
    state = app.session_state["setup_state"]
    assert state.rule_pack.id == "stanley-ou-2023"
    assert state.timetable.slots
    assert state.snapshot.quality == "exact"
    assert {date(2026, 12, 25), date(2027, 1, 1)} <= set(state.semester.holidays)
    _step(app, "Semester")
    assert all(widget.proto.format == "DD/MM/YYYY" for widget in app.date_input)
    assert "25/12/2026\n01/01/2027" in app.text_area[0].value
    assert "setup_state" not in _app().session_state


def test_loading_sample_over_existing_semester_requires_confirmation() -> None:
    app = _sample_app()
    _step(app, "Cancellations")
    _button(app, "Mark as cancelled").click().run()
    before = app.session_state["setup_state"]
    assert before.records
    assert _button(app, "Try with sample data").proto.disabled
    app.run()
    assert app.session_state["setup_state"] == before

    _checkbox(app, "Replace my semester with sample data").check().run()
    assert not _button(app, "Try with sample data").proto.disabled
    _button(app, "Try with sample data").click().run()
    app.radio(key="navigation").set_value("Setup").run()
    assert not app.exception
    assert not app.session_state["setup_state"].records
    assert not _checkbox(app, "Replace my semester with sample data").value


@pytest.mark.parametrize("page", ["Overview", "Plan leave"])
def test_empty_page_sample_requires_confirmation_for_saved_data(page: str) -> None:
    sample = _sample_app().session_state["setup_state"]
    before = empty_state(sample.semester, sample.rule_pack)
    before.snapshot = sample.snapshot
    app = _app()
    _restore(app, before)
    app.radio(key="navigation").set_value(page).run()
    assert not app.exception
    assert _button(app, "Try a sample").proto.disabled
    app.run()
    assert app.session_state["setup_state"] == before
    _checkbox(app, "Replace my semester with sample data").check().run()
    assert not _button(app, "Try a sample").proto.disabled
    _button(app, "Try a sample").click().run()
    assert not app.exception
    assert app.session_state["setup_state"].timetable.subjects
    assert app.session_state["route"] == "Overview"


def test_empty_page_sample_requires_confirmation_for_saved_custom_rules() -> None:
    app = _app()
    _selectbox(app, "College rules").select("My college's rules").run()
    app.text_input[0].set_value("76.25")
    app.number_input[0].set_value(4)
    _button(app, "Use my college's rules").click().run()
    assert not app.exception
    before = app.session_state["custom_setup_rule"]
    app.radio(key="navigation").set_value("Overview").run()
    assert _button(app, "Try a sample").proto.disabled
    app.run()
    assert app.session_state["custom_setup_rule"] == before
    _checkbox(app, "Replace my semester with sample data").check().run()
    _button(app, "Try a sample").click().run()
    assert "custom_setup_rule" not in app.session_state
    assert app.session_state["route"] == "Overview"


def test_personal_backup_is_only_built_on_request_and_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exported: list[BackupState] = []

    def track_export(state: BackupState) -> bytes:
        exported.append(state)
        return export_backup(state)

    monkeypatch.setattr(setup, "export_backup", track_export)
    app = _sample_app()
    _step(app, "Backup")
    assert not exported
    assert next(
        widget for widget in app.download_button if widget.label == "Download my backup"
    ).proto.disabled
    assert "prepared_backup" not in app.session_state

    _button(app, "Prepare my backup").click().run()
    assert len(exported) == 1
    assert import_backup(app.session_state["prepared_backup"]) == exported[0]
    download = next(
        widget for widget in app.download_button if widget.label == "Download my backup"
    )
    assert not download.proto.disabled
    download.click().run()
    assert not app.exception
    assert len(exported) == 1
    assert "prepared_backup" not in app.session_state
    assert next(
        widget for widget in app.download_button if widget.label == "Download my backup"
    ).proto.disabled

    _button(app, "Prepare my backup").click().run()
    _snapshot_quality(app, "Roughly")
    _step(app, "Backup")
    assert app.radio(key="setup_step").value == "Starting attendance"
    _button(app, "Discard unsaved changes").click().run()
    assert app.radio(key="setup_step").value == "Backup"
    assert not app.exception
    assert len(exported) == 2
    assert "prepared_backup" not in app.session_state
    assert next(
        widget for widget in app.download_button if widget.label == "Download my backup"
    ).proto.disabled


@pytest.mark.parametrize(
    ("label", "preset"),
    [("Stanley 2023–24", "stanley-ou-2023"), ("Per-subject example", "per-subject-example")],
)
def test_selecting_preset_shows_every_unverified_item(label: str, preset: str) -> None:
    app = _app()
    _selectbox(app, "College rules").select(label).run()
    expected = unverified_items(load_rule_pack(_PROJECT / "rule_packs" / f"{preset}.yaml"))

    assert not app.exception
    assert any("Not yet confirmed" in item.value for item in app.markdown)
    details = next(item for item in app.expander if item.label == "Rule details")
    assert all(any(escape(item) in line.value for line in details.markdown) for item in expected)


def test_imported_timetable_text_is_plain_text() -> None:
    app = _sample_app()
    state = app.session_state["setup_state"]
    marker = "![x](https://example.com/x.png)"
    shared = json.loads(export_timetable(state, college_label=marker, class_label=marker))
    shared["timezone"] = marker
    shared["subjects"][0]["name"] = marker
    _step(app, "Timetable")
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Import a class timetable"
    ).run()
    app.file_uploader[0].upload("class.chhutti-timetable.json", json.dumps(shared).encode()).run()

    assert not app.exception
    assert not any(marker in item.value for item in [*app.markdown, *app.caption])
    assert sum(marker in item.value for item in app.text) == 3
    assert marker in app.dataframe[0].value["Subject"].tolist()

    assert _button(app, "Apply timetable").proto.disabled
    _checkbox(app, "Replace my existing timetable").check().run()
    _button(app, "Apply timetable").click().run()
    app.radio(key="navigation").set_value("Overview").run()
    assert not app.exception
    assert not any(marker in item.value for item in [*app.markdown, *app.caption])
    assert not any(marker in item.label for item in app.expander)


def test_timetable_for_new_semester_requires_reset_confirmation() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    shared_state = stanley_sample(before.rule_pack, before.semester.end_date + timedelta(days=90))
    share = export_timetable(shared_state, semester_id="next-semester")
    _step(app, "Timetable")
    assert any(widget.label == "Download class timetable" for widget in app.download_button)
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Import a class timetable"
    ).run()
    upload = next(item for item in app.file_uploader if item.label.startswith("Import a"))
    upload.upload("class.chhutti-timetable.json", share, "application/json").run()

    assert not app.exception
    assert "Timetable preview" in [item.value for item in app.markdown]
    assert _button(app, "Apply timetable").proto.disabled
    assert app.session_state["setup_state"] == before

    _checkbox(app, "Replace my existing timetable").check().run()
    assert _button(app, "Apply timetable").proto.disabled
    _checkbox(app, "Reset my attendance").check().run()
    assert not _button(app, "Apply timetable").proto.disabled
    _button(app, "Apply timetable").click().run()

    assert not app.exception
    after = app.session_state["setup_state"]
    assert after.semester.id == "next-semester"
    assert after.snapshot.quality == "unknown"
    assert after.snapshot.as_of == shared_state.semester.start_date


def _spreadsheet_method(app: AppTest) -> None:
    _step(app, "Timetable")
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Upload Excel or CSV"
    ).run()


def test_spreadsheet_import_on_empty_timetable() -> None:
    app = _app()
    _step(app, "Semester")
    for label, value in (
        ("Start date", date(2026, 9, 7)),
        ("End date", date(2026, 12, 31)),
        ("Exam cutoff", date(2026, 12, 23)),
    ):
        _date_input(app, label).set_value(value)
    _button(app, "Next").click().run()
    before = app.session_state["setup_state"]
    assert not before.timetable.subjects
    _spreadsheet_method(app)
    app.file_uploader[0].upload("class.csv", timetable_template(".csv")).run()
    assert not any(item.label == "Replace my existing timetable" for item in app.checkbox)
    assert not _button(app, "Use this timetable").proto.disabled
    assert app.session_state["setup_state"] == before
    _button(app, "Use this timetable").click().run()
    assert not app.exception
    assert len(app.session_state["setup_state"].timetable.slots) == 2


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_spreadsheet_preview_confirmation_apply_and_share(extension: str) -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _spreadsheet_method(app)
    app.file_uploader[0].upload(f"class{extension}", timetable_template(extension)).run()

    assert not app.exception
    assert not app.error
    assert _button(app, "Use this timetable").proto.disabled
    assert app.session_state["setup_state"] == before
    assert [frame.value["Subject"].tolist() for frame in app.dataframe] == [
        ["Data Structures"],
        ["Programming Lab"],
    ]
    _checkbox(app, "Replace my existing timetable").check().run()
    assert not _button(app, "Use this timetable").proto.disabled
    _button(app, "Next").click().run()
    assert app.session_state["setup_state"] == before
    assert app.radio(key="setup_step").value == "Timetable"
    _button(app, "Use this timetable").click().run()
    assert not app.exception
    assert not app.error
    after = app.session_state["setup_state"]
    assert after.semester == before.semester
    assert after.timetable.revision == before.timetable.revision + 1
    assert [(subject.name, subject.kind) for subject in after.timetable.subjects] == [
        ("Data Structures", "theory"),
        ("Programming Lab", "lab"),
    ]
    assert [slot.periods for slot in after.timetable.slots] == [1, 3]
    download = next(
        item for item in app.download_button if item.label == "Download class timetable"
    )
    assert not download.proto.disabled
    share = export_timetable(after)
    preview = preview_timetable(share)
    assert preview.weekly_slot_count == 2
    assert preview.periods_per_week == 4
    # The classmate workflow can consume the uploaded timetable's share.
    next(item for item in app.radio if item.label == "Timetable setup").set_value(
        "Import a class timetable"
    ).run()
    app.file_uploader[0].upload("class.chhutti-timetable.json", share).run()
    assert _button(app, "Apply timetable").proto.disabled
    _checkbox(app, "Replace my existing timetable").check().run()
    _button(app, "Apply timetable").click().run()
    assert not app.exception
    assert app.session_state["setup_state"].timetable == after.timetable


def test_excel_sheet_selection_and_plain_text() -> None:
    app = _sample_app()
    _spreadsheet_method(app)
    marker = "![x](https://example.com/x.png) <b>Lab</b>"
    workbook = Workbook()
    other = workbook.active
    assert other is not None
    other.title = "Other"
    other.append(COLUMNS)
    other.append(("Other subject", "theory", "Tuesday", "09:00", "10:00", 1))
    sheet = workbook.create_sheet("Timetable")
    sheet.append(COLUMNS)
    sheet.append((marker, "lab", "Monday", time(9), time(12), 3))
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    app.file_uploader[0].upload("class.xlsx", buffer.getvalue()).run()
    assert not app.exception
    assert _selectbox(app, "Worksheet").value == "Timetable"
    assert app.dataframe[0].value["Subject"].tolist() == [marker]
    assert not any(marker in item.value for item in [*app.markdown, *app.caption])

    _checkbox(app, "Replace my existing timetable").check().run()
    _selectbox(app, "Worksheet").select("Other").run()
    assert app.dataframe[0].value["Subject"].tolist() == ["Other subject"]
    assert _button(app, "Use this timetable").proto.disabled
    _selectbox(app, "Worksheet").select("Timetable").run()
    _checkbox(app, "Replace my existing timetable").check().run()
    _button(app, "Use this timetable").click().run()
    assert app.session_state["setup_state"].timetable.subjects[0].name == marker
    assert app.dataframe[0].value["Subject"].tolist() == [marker]
    app.radio(key="navigation").set_value("Overview").run()
    assert not app.exception
    assert not any(marker in item.value for item in [*app.markdown, *app.caption])


def test_spreadsheet_errors_keep_saved_timetable() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _spreadsheet_method(app)
    bad_day = "![bad](https://example.com/x.png)"
    data = (",".join(COLUMNS) + f"\n,unknown,{bad_day},25:00,11:00,0\n").encode()
    app.file_uploader[0].upload("class.csv", data).run()
    assert app.error
    assert sum(item.value.startswith("Row 2:") for item in app.text) == 5
    assert any(bad_day in item.value for item in app.text)
    assert not any(bad_day in item.value for item in [*app.markdown, *app.caption, *app.error])
    assert not any(item.label == "Use this timetable" for item in app.button)
    _button(app, "Next").click().run()
    assert app.session_state["setup_state"] == before
    assert app.radio(key="setup_step").value == "Timetable"


def test_spreadsheet_keeps_extra_session_and_subject_after_confirmation(
    backup_state: BackupState,
) -> None:
    app = _app()
    _restore(app, backup_state)
    before = app.session_state["setup_state"]
    assert before.timetable.extra_sessions
    _spreadsheet_method(app)
    app.file_uploader[0].upload("class.csv", timetable_template(".csv")).run()
    extra_subject = next(subject for subject in before.timetable.subjects if subject.id == "lab")
    assert app.dataframe[-1].value["Subject"].tolist() == [extra_subject.name]
    _checkbox(app, "Replace my existing timetable").check().run()
    assert _button(app, "Use this timetable").proto.disabled
    assert app.session_state["setup_state"] == before
    _checkbox(app, "Keep these extra classes and their subjects").check().run()
    _button(app, "Use this timetable").click().run()
    updated = app.session_state["setup_state"]
    assert not app.exception
    assert extra_subject in updated.timetable.subjects
    assert updated.timetable.extra_sessions == before.timetable.extra_sessions
    assert {rec.subject_id for rec in updated.records} == {extra_subject.id}


@pytest.mark.parametrize("start", ["08:00", "09:00"])
def test_spreadsheet_extra_conflict_requires_resolution(
    backup_state: BackupState, start: str
) -> None:
    app = _app()
    _restore(app, backup_state)
    before = app.session_state["setup_state"]
    _spreadsheet_method(app)
    data = (",".join(COLUMNS) + f"\nLab,lab,Sunday,{start},12:00,3\n").encode()
    app.file_uploader[0].upload("collision.csv", data).run()
    _checkbox(app, "Replace my existing timetable").check().run()
    assert _button(app, "Use this timetable").proto.disabled
    assert any("overlap" in warning.value.lower() for warning in app.warning)
    assert app.session_state["setup_state"] == before
    _checkbox(
        app, "Remove these conflicting extra classes and their attendance entries"
    ).check().run()
    _button(app, "Use this timetable").click().run()
    assert not app.exception
    after = app.session_state["setup_state"]
    assert not after.timetable.extra_sessions
    assert not any(record.occurrence_id.startswith("private-makeup@") for record in after.records)
    occurrences = expand_schedule(
        after.semester, after.timetable, after.rule_pack, date(2026, 9, 13), date(2026, 9, 13)
    )
    assert len(occurrences) == 1
    assert occurrences[0].weight == 3


def test_spreadsheet_requires_confirmation_when_extra_class_end_is_unknown(
    backup_state: BackupState,
) -> None:
    app = _app()
    _restore(app, backup_state)
    before = app.session_state["setup_state"]
    _spreadsheet_method(app)
    data = (",".join(COLUMNS) + "\nLab,lab,Sunday,11:00,14:00,3\n").encode()
    app.file_uploader[0].upload("later.csv", data).run()
    _checkbox(app, "Replace my existing timetable").check().run()
    assert _button(app, "Use this timetable").proto.disabled
    assert app.session_state["setup_state"] == before
    next(
        radio for radio in app.radio if radio.label == "Resolve these extra class times"
    ).set_value("These extra classes finish before the uploaded classes start").run()
    _button(app, "Use this timetable").click().run()
    assert not app.exception
    assert (
        app.session_state["setup_state"].timetable.extra_sessions == before.timetable.extra_sessions
    )


def test_spreadsheet_limits_rendered_validation_messages() -> None:
    app = _sample_app()
    _spreadsheet_method(app)
    data = (",".join(COLUMNS) + "\n" + ",x,x,x,x,0\n" * 100).encode()
    app.file_uploader[0].upload("many-errors.csv", data).run()
    assert sum(item.value.startswith("Row ") for item in app.text) == 20
    assert any("…and 580 more" in item.value for item in app.text)


def test_spreadsheet_cannot_replace_state_with_unexportable_timetable() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _spreadsheet_method(app)
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(COLUMNS)
    for i in range(800):
        j = i + 1
        sheet.append(
            (
                f"Subject {i} " + "x" * 200,
                "theory",
                "Monday",
                f"{i // 60:02}:{i % 60:02}",
                f"{j // 60:02}:{j % 60:02}",
                1,
            )
        )
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    app.file_uploader[0].upload("large.xlsx", buffer.getvalue()).run()
    assert any(
        "backup" in error.value.lower() or "share" in error.value.lower() for error in app.error
    )
    assert not any(
        button.label == "Use this timetable" and not button.proto.disabled for button in app.button
    )
    assert app.session_state["setup_state"] == before


def test_manual_timetable_rejects_control_characters() -> None:
    app = _sample_app()
    _step(app, "Timetable")
    before = app.session_state["setup_state"]
    next(widget for widget in app.text_input if widget.label == "Subject").set_value("Lab\tName")
    next(widget for widget in app.time_input if widget.label == "Start time").set_value(time(6))
    next(widget for widget in app.time_input if widget.label == "End time").set_value(time(7))
    _button(app, "Add class").click().run()
    assert any("single-line" in error.value or "control" in error.value for error in app.error)
    assert app.session_state["setup_state"] == before


@pytest.mark.parametrize("new_start", [date(2026, 11, 1), date(2026, 12, 12)])
def test_manual_semester_date_changes_require_attendance_reset(new_start: date) -> None:
    app = _sample_app()
    _step(app, "Cancellations")
    _button(app, "Mark as cancelled").click().run()
    before = app.session_state["setup_state"]
    _step(app, "Semester")
    _date_input(app, "Start date").set_value(new_start)
    _button(app, "Save semester").click().run()

    assert not app.exception
    assert any("attendance will be reset" in warning.value for warning in app.warning)
    assert app.session_state["setup_state"] == before

    _checkbox(app, "Reset my attendance").check()
    _button(app, "Save semester").click().run()
    assert not app.exception
    after = app.session_state["setup_state"]
    assert after.semester.start_date == new_start
    assert after.snapshot.quality == "unknown"
    assert after.snapshot.as_of == new_start
    assert not after.records
    assert after.timetable == before.timetable


def test_holiday_only_edit_keeps_snapshot_without_reset_confirmation() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _step(app, "Semester")
    app.text_area[0].set_value("25/12/2026\n01/01/2027")
    _button(app, "Save semester").click().run()

    assert not app.exception
    assert not app.error
    after = app.session_state["setup_state"]
    assert after.snapshot == before.snapshot
    assert after.semester.holidays == [date(2026, 12, 25), date(2027, 1, 1)]


def test_invalid_snapshot_leaves_saved_state_intact() -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    _step(app, "Starting attendance")
    next(widget for widget in app.number_input if widget.label == "Attended").set_value(40)
    next(widget for widget in app.number_input if widget.label == "Total counted").set_value(30)
    _button(app, "Save attendance snapshot").click().run()

    assert not app.exception
    assert "Attended cannot be greater than total counted." in [item.value for item in app.error]
    assert app.session_state["setup_state"] == before


@pytest.mark.parametrize(
    ("cutoff", "inclusive", "latest"),
    [
        (date(2026, 12, 15), True, _TODAY),
        (date(2026, 12, 8), True, date(2026, 12, 8)),
        (date(2026, 12, 8), False, date(2026, 12, 7)),
    ],
)
def test_snapshot_date_is_bounded_by_today_and_counted_cutoff(
    cutoff: date, inclusive: bool, latest: date
) -> None:
    sample = _sample_app().session_state["setup_state"]
    rule = sample.rule_pack
    before = sample.model_copy(
        update={
            "rule_pack": rule.model_copy(
                update={"cutoff": rule.cutoff.model_copy(update={"inclusive": inclusive})}
            ),
            "semester": sample.semester.model_copy(update={"exam_cutoff_date": cutoff}),
            "snapshot": sample.snapshot.model_copy(update={"as_of": date(2026, 12, 1)}),
        }
    )
    app = _app()
    _restore(app, before)
    _step(app, "Starting attendance")
    _date_input(app, "Attendance as of").set_value(latest + timedelta(days=1))
    _button(app, "Save attendance snapshot").click().run()

    assert not app.exception
    assert any(f"on or before {latest:%d/%m/%Y}" in error.value for error in app.error)
    assert app.session_state["setup_state"] == before

    _date_input(app, "Attendance as of").set_value(latest)
    _button(app, "Save attendance snapshot").click().run()
    assert not app.exception
    assert not app.error
    assert app.session_state["setup_state"].snapshot.as_of == latest


def test_custom_rules_and_manual_lab_row_use_the_configured_default() -> None:
    app = _app()
    _selectbox(app, "College rules").select("My college's rules").run()
    app.text_input[0].set_value("76.25")
    app.number_input[0].set_value(4)
    _button(app, "Use my college's rules").click().run()
    _button(app, "Next").click().run()
    for widget, value in zip(
        app.date_input, [date(2026, 7, 1), date(2026, 12, 31), date(2026, 12, 15)], strict=True
    ):
        widget.set_value(value)
    _button(app, "Save semester").click().run()
    _button(app, "Next").click().run()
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
    _selectbox(app, "College rules").select("Per-subject example").run()
    _button(app, "Use these rules").click().run()
    _snapshot_quality(app, "Roughly")
    new_date = _TODAY - timedelta(days=2)
    _date_input(app, "Attendance as of").set_value(new_date).run()
    assert f"classes per subject as of {new_date:%d/%m/%Y}?" in app.code[0].value
    assert "approved OD" not in app.code[0].value

    fields = (widget for widget in app.number_input if widget.label != "Periods")
    for widget, value in zip(fields, [6, 8, 8, 10] * 3, strict=True):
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

    _snapshot_quality(app, "I don't know")
    assert "approved OD" not in app.code[0].value
    _button(app, "Save attendance snapshot").click().run()
    assert app.session_state["setup_state"].snapshot.quality == "unknown"


def test_class_in_charge_message_uses_periods_overall_and_od_for_stanley() -> None:
    app = _sample_app()
    _snapshot_quality(app, "I don't know")

    assert not app.exception
    assert app.code[0].value == (
        "Could you please share my attended and total counted periods overall as of 10/12/2026, "
        "including approved OD exclusions?"
    )


@pytest.mark.parametrize(
    ("problem", "expected"),
    [
        ("future", "on or before 11/12/2026"),
        ("cutoff", "on or before 09/12/2026"),
        ("before start", "on or after 30/10/2026"),
        ("scope", "attendance scope does not match"),
        ("foreign subject", "subject missing from its timetable"),
    ],
)
def test_incompatible_backup_snapshot_does_not_replace_state(problem: str, expected: str) -> None:
    app = _sample_app()
    before = app.session_state["setup_state"]
    semester, rule, snapshot = before.semester, before.rule_pack, before.snapshot
    if problem == "future":
        snapshot = snapshot.model_copy(update={"as_of": _TODAY + timedelta(days=1)})
    elif problem == "cutoff":
        semester = semester.model_copy(update={"exam_cutoff_date": snapshot.as_of})
        rule = rule.model_copy(
            update={"cutoff": rule.cutoff.model_copy(update={"inclusive": False})}
        )
    elif problem == "before start":
        snapshot = snapshot.model_copy(update={"as_of": semester.start_date - timedelta(days=1)})
    else:
        subject_id = before.timetable.subjects[0].id
        if problem == "foreign subject":
            rule = load_rule_pack(_PROJECT / "rule_packs" / "per-subject-example.yaml")
            semester = semester.model_copy(
                update={"rule_pack_id": rule.id, "rule_pack_version": rule.version}
            )
            subject_id = "missing-subject"
        snapshot = AttendanceSnapshot(
            as_of=snapshot.as_of,
            scope="per_subject",
            buckets=[
                AttendanceBucket(subject_id=subject_id, attended_periods=7, counted_periods=9)
            ],
            quality="exact",
            source="Synthetic test backup",
        )
    _restore(
        app,
        before.model_copy(update={"semester": semester, "rule_pack": rule, "snapshot": snapshot}),
    )

    assert not app.exception
    assert any(expected in error.value for error in app.error)
    assert app.session_state["setup_state"] == before


@pytest.mark.parametrize("quality", ["unknown", "exact"])
def test_restore_backup_before_semester_starts(backup_state: BackupState, quality: str) -> None:
    start = _TODAY + timedelta(days=1)
    semester = backup_state.semester.model_copy(
        update={
            "start_date": start,
            "end_date": start + timedelta(days=30),
            "exam_cutoff_date": start + timedelta(days=30),
            "holidays": [],
        }
    )
    state = empty_state(semester, backup_state.rule_pack)
    if quality == "exact":
        state.snapshot = backup_state.snapshot.model_copy(update={"as_of": start})

    app = _app()
    _restore(app, state)

    assert not app.exception
    if quality == "unknown":
        assert not app.error
        assert app.session_state["setup_state"] == state
    else:
        assert any("Invalid backup snapshot date" in error.value for error in app.error)
        assert "setup_state" not in app.session_state


def test_cancellation_cannot_overwrite_an_existing_attendance_record() -> None:
    sample = _sample_app().session_state["setup_state"]
    selected = expand_schedule(
        sample.semester, sample.timetable, sample.rule_pack, _TODAY, _TODAY + timedelta(days=6)
    )[0]
    record = AttendanceRecord(
        occurrence_id=selected.occurrence_id,
        date=selected.date,
        subject_id=selected.subject_id,
        status="present",
    )
    before = sample.model_copy(update={"records": [record]})
    app = _app()
    _restore(app, before)
    _step(app, "Cancellations")

    assert not app.exception
    assert _selectbox(app, "Upcoming class").value == selected.occurrence_id
    assert _button(app, "Mark as cancelled").proto.disabled
    assert "This class already has an attendance entry." in [item.value for item in app.caption]
    app.run()
    assert app.session_state["setup_state"] == before


def test_cancellation_survives_backup_and_can_be_unmarked() -> None:
    app = _sample_app()
    _step(app, "Cancellations")
    _button(app, "Mark as cancelled").click().run()
    cancelled = app.session_state["setup_state"]
    assert cancelled.records[0].status == "cancelled"

    restored = _app()
    _restore(restored, cancelled)
    assert not restored.exception
    assert restored.session_state["setup_state"] == cancelled

    _step(restored, "Cancellations")
    _button(restored, "Unmark cancellation").click().run()
    assert not restored.exception
    assert restored.session_state["setup_state"].records == []


def test_add_a_class_form_saves_a_row_for_review_and_editing() -> None:
    app = _sample_app()
    _step(app, "Timetable")
    next(widget for widget in app.text_input if widget.label == "Subject").set_value("Physics Lab")
    _selectbox(app, "Kind").select("lab")
    _selectbox(app, "Weekday").select("Friday")
    app.time_input[0].set_value(time(10))
    app.time_input[1].set_value(time(13))
    next(widget for widget in app.number_input if widget.label == "Periods").set_value(2)
    _button(app, "Add class").click().run()

    assert not app.exception
    assert not app.error
    timetable = app.session_state["setup_state"].timetable
    subject = next(subject for subject in timetable.subjects if subject.name == "Physics Lab")
    slot = next(slot for slot in timetable.slots if slot.subject_id == subject.id)
    assert subject.kind == "lab"
    assert (slot.weekday, slot.start_time, slot.end_time, slot.periods) == (
        4,
        time(10),
        time(13),
        2,
    )
    assert "Physics Lab" in app.dataframe[0].value["Subject"].tolist()
