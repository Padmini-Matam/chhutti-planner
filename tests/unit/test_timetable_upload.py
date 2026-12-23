"""Strict validation, template round-trips and attendance weights for timetable uploads."""

import csv
import json
import tomllib
from datetime import date, time
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
import pytest
from openpyxl import Workbook

from chhutti.adapters.json_files import BackupState, export_backup, import_backup
from chhutti.adapters.timetable_share import export_timetable, preview_timetable
from chhutti.adapters.timetable_upload import (
    COLUMNS,
    MAX_UPLOAD_BYTES,
    SpreadsheetValidationError,
    parse_timetable_rows,
    timetable_template,
    worksheet_names,
)
from chhutti.engine.schedule import expand_schedule
from chhutti.ui.timetable import _read_rows

_THEORY = ("Data Structures", "theory", "Monday", "09:00", "10:00", 1)
_LAB = ("Programming Lab", "lab", "Thursday", "14:00", "17:00", 3)


def _file(extension: str, *rows: tuple[object, ...]) -> bytes:
    if extension == ".csv":
        buffer = StringIO(newline="")
        csv.writer(buffer).writerows(rows)
        return buffer.getvalue().encode("utf-8-sig")
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_template_matches_manual_entry_and_does_not_double_weight_lab(
    extension: str, backup_state: BackupState
) -> None:
    parsed = parse_timetable_rows(f"template{extension}", timetable_template(extension))
    assert parsed == [_THEORY, _LAB]
    empty = backup_state.timetable.model_copy(
        update={"subjects": [], "slots": [], "extra_sessions": []}
    )
    state = backup_state.model_copy(update={"timetable": empty})
    manual = _read_rows(pd.DataFrame([_THEORY, _LAB], columns=COLUMNS), state)
    # Both routes use the same identity and period handling. Replacing the same
    # rows reuses the subject and slot IDs, changing only the timetable revision.
    uploaded = _read_rows(
        pd.DataFrame(parsed, columns=COLUMNS),
        state.model_copy(update={"timetable": manual}),
        preserve_unused_subjects=False,
    )
    assert uploaded == manual.model_copy(update={"revision": manual.revision + 1})

    for mode, expected in (("periods", [1, 3]), ("sessions", [1, 1])):
        counting = state.rule_pack.counting.model_copy(
            update={"mode": mode, "default_lab_periods": 5}
        )
        rule = state.rule_pack.model_copy(update={"counting": counting})
        occurrences = expand_schedule(
            state.semester, uploaded, rule, date(2026, 9, 7), date(2026, 9, 13)
        )
        assert [occurrence.scheduled_periods for occurrence in occurrences] == [1, 3]
        assert [occurrence.weight for occurrence in occurrences] == expected


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
@pytest.mark.parametrize(
    ("column", "value", "expected"),
    [
        (0, None, "subject name"),
        (0, "   ", "subject name"),
        (1, "lecture", "kind 'lecture' isn't recognised"),
        (1, None, "kind"),
        (2, "Mon.", "day 'Mon.' isn't recognised"),
        (2, None, "day"),
        (3, "9:00", "valid start time"),
        (3, "24:00", "valid start time"),
        (3, None, "valid start time"),
        (4, "09:60", "valid end time"),
        (4, None, "valid end time"),
        (4, "08:00", "end time must be later"),
        (4, "09:00", "end time must be later"),
        (5, None, "positive whole number"),
        (5, 0, "positive whole number"),
        (5, -2, "positive whole number"),
        (5, 1.5, "positive whole number"),
        (5, True, "positive whole number"),
        (5, 2**53, "positive whole number"),
        (5, "three", "positive whole number"),
    ],
)
def test_invalid_fields_include_row_number(
    extension: str, column: int, value: object, expected: str
) -> None:
    row = list(_THEORY)
    row[column] = value
    with pytest.raises(SpreadsheetValidationError) as error:
        parse_timetable_rows(f"class{extension}", _file(extension, COLUMNS, tuple(row)))
    assert any(issue.startswith("Row 2:") and expected in issue for issue in error.value.issues)


def test_excel_requires_a_text_subject() -> None:
    with pytest.raises(SpreadsheetValidationError, match="Row 2: enter a subject name"):
        parse_timetable_rows("class.xlsx", _file(".xlsx", COLUMNS, (42, *_THEORY[1:])))


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_all_fields_duplicate_and_overlapping_slots_reported_together(extension: str) -> None:
    invalid = ("", "unknown", "Mon.", "bad", "bad", 0)
    overlap = ("Nested class", "theory", "Monday", "09:30", "09:45", 1)
    duplicate = _THEORY
    with pytest.raises(SpreadsheetValidationError) as error:
        parse_timetable_rows(
            f"class{extension}", _file(extension, COLUMNS, invalid, _THEORY, duplicate, overlap)
        )
    issues = error.value.issues
    assert sum(issue.startswith("Row 2:") for issue in issues) == 6
    assert any("Row 4: duplicate slot (row 3)" in issue for issue in issues)
    assert any("Row 5: overlaps row 3" in issue for issue in issues)


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_adjacent_slots_same_subject_and_different_days_are_valid(extension: str) -> None:
    adjacent = (*_THEORY[:3], "10:00", "11:00", 1)
    other_kind = (_THEORY[0], "lab", "Tuesday", "09:00", "10:00", 2)
    rows = [_THEORY, adjacent, other_kind]
    assert parse_timetable_rows(f"class{extension}", _file(extension, COLUMNS, *rows)) == rows


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_header_and_empty_file_errors(extension: str) -> None:
    for header in (COLUMNS[:-1], (*COLUMNS[:-1], "Period"), (*COLUMNS[:-1], "Subject")):
        with pytest.raises(SpreadsheetValidationError, match="Row 1:"):
            parse_timetable_rows(f"class{extension}", _file(extension, header, _THEORY))
    with pytest.raises(SpreadsheetValidationError, match="Row 2: add at least one"):
        parse_timetable_rows(f"class{extension}", _file(extension, COLUMNS))
    with pytest.raises(SpreadsheetValidationError, match="Row 2: unexpected cells"):
        parse_timetable_rows(f"class{extension}", _file(extension, COLUMNS, (*_THEORY, "extra")))


def test_native_excel_time_and_worksheet_selection() -> None:
    workbook = Workbook()
    first = workbook.active
    assert first is not None
    first.title = "Other"
    first.append(COLUMNS)
    first.append(_LAB)
    sheet = workbook.create_sheet("Timetable")
    sheet.append(COLUMNS)
    sheet.append((*_THEORY[:3], time(9), time(10), 1))
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    data = buffer.getvalue()
    assert worksheet_names("class.xlsx", data) == ("Other", "Timetable")
    assert parse_timetable_rows("class.xlsx", data) == [_THEORY]
    assert parse_timetable_rows("class.xlsx", data, sheet_name="Other") == [_LAB]
    with pytest.raises(ValueError, match="Choose a worksheet"):
        parse_timetable_rows("class.xlsx", data, sheet_name="Missing")


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_blank_rows_and_column_order(extension: str) -> None:
    ordered = tuple(reversed(COLUMNS))
    valid = tuple(reversed(_THEORY))
    invalid = tuple(reversed((*_LAB[:5], None)))
    data = _file(extension, ordered, (), valid, (), invalid)
    with pytest.raises(SpreadsheetValidationError, match="Row 5: periods"):
        parse_timetable_rows(f"class{extension}", data)


@pytest.mark.parametrize("filename", ["class.xls", "class.xlsm", "class.txt", "class.xlsx.exe"])
def test_extension_limit(filename: str) -> None:
    for read in (worksheet_names, parse_timetable_rows):
        with pytest.raises(ValueError, match=".xlsx or .csv"):
            read(filename, b"file")


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_size_limit(extension: str) -> None:
    for read in (worksheet_names, parse_timetable_rows):
        with pytest.raises(ValueError, match="256 KB"):
            read(f"class{extension}", b"x" * (MAX_UPLOAD_BYTES + 1))
    if extension == ".csv":
        data = timetable_template(extension)
        data += b"\n" * (MAX_UPLOAD_BYTES - len(data))
        assert parse_timetable_rows("class.csv", data) == [_THEORY, _LAB]


def test_excel_formulas_and_renamed_macros_are_rejected() -> None:
    data = _file(".xlsx", COLUMNS, ("=1+1", *_THEORY[1:]), (*_LAB[:5], "=1+2"))
    with pytest.raises(SpreadsheetValidationError) as error:
        parse_timetable_rows("formulas.xlsx", data)
    assert "Row 2: cell A2 contains a formula." in error.value.issues
    assert "Row 3: cell F3 contains a formula." in error.value.issues
    buffer = BytesIO(timetable_template(".xlsx"))
    with ZipFile(buffer, "a") as archive:
        archive.writestr("xl/vbaProject.bin", b"synthetic macro marker")
    with pytest.raises(ValueError, match="macros"):
        parse_timetable_rows("renamed.xlsx", buffer.getvalue())


def test_invalid_files_are_rejected() -> None:
    with pytest.raises(ValueError, match="UTF-8"):
        parse_timetable_rows("class.csv", b"\xff")
    with pytest.raises(ValueError, match="Unable to read"):
        parse_timetable_rows("class.xlsx", b"invalid zip")
    data = timetable_template(".csv") + b'"unterminated'
    with pytest.raises(SpreadsheetValidationError, match="Row 4: invalid CSV formatting"):
        parse_timetable_rows("class.csv", data)


def test_excel_rejects_oversized_expansion_and_xml_entities() -> None:
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", b"x" * (17 * 1024 * 1024))
    assert len(buffer.getvalue()) < MAX_UPLOAD_BYTES
    with pytest.raises(ValueError, match="expanded size limit"):
        parse_timetable_rows("class.xlsx", buffer.getvalue())

    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", b'<!DOCTYPE sheet [<!ENTITY sample "example">]>')
    with pytest.raises(ValueError, match="XML entities"):
        parse_timetable_rows("class.xlsx", buffer.getvalue())


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_upload_diagnostics_are_bounded(extension: str) -> None:
    invalid = ("", "unknown", "Mon.", "bad", "bad", 0)
    with pytest.raises(SpreadsheetValidationError) as error:
        parse_timetable_rows(f"class{extension}", _file(extension, COLUMNS, *([invalid] * 100)))
    assert len(error.value.issues) == 20
    assert "…and 580 more" in str(error.value)


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_upload_rejects_long_cells(extension: str) -> None:
    data = _file(extension, COLUMNS, ("x" * 32767, *_THEORY[1:]))
    with pytest.raises(ValueError, match="256 characters") as error:
        parse_timetable_rows(f"class{extension}", data)
    assert len(str(error.value)) < 500


def test_excel_rejects_excessive_sheet_dimensions() -> None:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(COLUMNS)
    for column, value in enumerate(_THEORY, start=1):
        sheet.cell(1001, column, value)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    with pytest.raises(ValueError, match="row limit"):
        parse_timetable_rows("class.xlsx", buffer.getvalue())


def test_csv_rejects_excessive_rows() -> None:
    rows = [
        (
            "Subject",
            "theory",
            "Monday",
            f"{i // 60:02}:{i % 60:02}",
            f"{(i + 1) // 60:02}:{(i + 1) % 60:02}",
            1,
        )
        for i in range(1001)
    ]
    with pytest.raises(ValueError, match="row limit"):
        parse_timetable_rows("class.csv", _file(".csv", COLUMNS, *rows))


def test_excel_rejects_excessive_sheets() -> None:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.append(COLUMNS)
    sheet.append(_THEORY)
    for i in range(16):
        workbook.create_sheet(f"Sheet {i}")
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    with pytest.raises(ValueError, match="worksheet limit"):
        worksheet_names("class.xlsx", buffer.getvalue())


def test_csv_rejects_excessive_columns() -> None:
    with pytest.raises(ValueError, match="column limit"):
        parse_timetable_rows("class.csv", _file(".csv", COLUMNS, (*_THEORY, *([""] * 40))))


def test_excel_rejects_excessive_columns() -> None:
    data = _file(".xlsx", COLUMNS, (*_THEORY, *([None] * 26), ""))
    with pytest.raises(ValueError, match="column limit"):
        parse_timetable_rows("class.xlsx", data)


@pytest.mark.parametrize(
    "old,new", [(b'<row r="3">', b'<row r="2">'), (b'r="A3"', b'r="B3"'), (b'r="A3"', b'r="A2"')]
)
def test_excel_rejects_duplicate_or_inconsistent_coordinates(old: bytes, new: bytes) -> None:
    buffer = BytesIO()
    with ZipFile(BytesIO(timetable_template(".xlsx"))) as original:
        with ZipFile(buffer, "w", ZIP_DEFLATED) as modified:
            for member in original.infolist():
                contents = original.read(member)
                if member.filename == "xl/worksheets/sheet1.xml":
                    assert old in contents
                    contents = contents.replace(old, new)
                modified.writestr(member.filename, contents)
    with pytest.raises(ValueError, match="coordinate"):
        parse_timetable_rows("class.xlsx", buffer.getvalue())


@pytest.mark.parametrize("prefix", ["=", "+", "-", "@", "\t", "\r", "  ="])
@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_literal_formula_like_subject_is_rejected(prefix: str, extension: str) -> None:
    if extension == ".xlsx":
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.append(COLUMNS)
        sheet.append((prefix + "1+1", *_THEORY[1:]))
        sheet["A2"].data_type = "s"
        buffer = BytesIO()
        workbook.save(buffer)
        workbook.close()
        data = buffer.getvalue()
    else:
        data = _file(extension, COLUMNS, (prefix + "1+1", *_THEORY[1:]))
    with pytest.raises(ValueError, match="formula|control"):
        parse_timetable_rows(f"class{extension}", data)


@pytest.mark.parametrize("extension", [".csv", ".xlsx"])
def test_upload_rejects_multiline_subject(extension: str) -> None:
    data = _file(extension, COLUMNS, ("Lab\n\n# Eligible for exams", *_THEORY[1:]))
    with pytest.raises(ValueError, match="single.line"):
        parse_timetable_rows(f"class{extension}", data)


@pytest.mark.parametrize("value", ["Lab\n# Eligible", "Lab\x00Name", "=1+1", "  @SUM(1)"])
def test_json_imports_reject_unsafe_text(backup_state: BackupState, value: str) -> None:
    shared = json.loads(export_timetable(backup_state))
    shared["subjects"][0]["name"] = value
    with pytest.raises(ValueError, match="single.line|control|formula"):
        preview_timetable(json.dumps(shared).encode())
    backup = json.loads(export_backup(backup_state))
    backup["semester"]["label"] = value
    with pytest.raises(ValueError, match="single.line|control|formula"):
        import_backup(json.dumps(backup).encode())


@pytest.mark.parametrize("value", ["=1+1", "Lab\r# Eligible", "Lab\tName"])
def test_json_exports_revalidate_mutated_text(backup_state: BackupState, value: str) -> None:
    state = backup_state.model_copy(deep=True)
    state.timetable.subjects[0].name = value
    for export in (export_backup, export_timetable):
        with pytest.raises(ValueError, match="single.line|control|formula"):
            export(state)


def test_streamlit_raw_csv_downloads_are_disabled() -> None:
    config = Path(__file__).resolve().parents[2] / ".streamlit" / "config.toml"
    with config.open("rb") as file:
        assert tomllib.load(file)["client"].get("disableDataExport") is True
