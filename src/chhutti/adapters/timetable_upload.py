"""Read weekly timetable templates and validate spreadsheet uploads in memory."""

import csv
import re
import warnings
from collections.abc import Iterator
from datetime import time
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

MAX_UPLOAD_BYTES = 256 * 1024
_MAX_EXPANDED_BYTES = 16 * 1024 * 1024
_MAX_EXACT_PERIODS = 2**53 - 1  # The manual number input's exact integer range.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
COLUMNS = ("Subject", "Kind", "Weekday", "Start time", "End time", "Periods")
type TimetableRow = tuple[str, str, str, str, str, int]
type _FileRow = tuple[int, tuple[object, ...]]
_EXAMPLES: tuple[TimetableRow, ...] = (
    ("Data Structures", "theory", "Monday", "09:00", "10:00", 1),
    ("Programming Lab", "lab", "Thursday", "14:00", "17:00", 3),
)


class SpreadsheetValidationError(ValueError):
    """All row-level errors found in a spreadsheet."""

    def __init__(self, issues: list[str]) -> None:
        self.issues = tuple(issues)
        super().__init__("\n".join(issues))


def timetable_template(extension: str) -> bytes:
    """Return a CSV or Excel template with explicit theory and lab periods."""
    if extension == ".csv":
        buffer = StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(COLUMNS)
        writer.writerows(_EXAMPLES)
        return buffer.getvalue().encode("utf-8")
    if extension == ".xlsx":
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.title = "Timetable"
        sheet.append(COLUMNS)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        sheet.column_dimensions["A"].width = 25
        sheet.column_dimensions["C"].width = 15
        for row in _EXAMPLES:
            sheet.append(row)
        buffer = BytesIO()
        workbook.save(buffer)
        workbook.close()
        return buffer.getvalue()
    raise ValueError("Choose .xlsx or .csv.")


def _check_upload(filename: str, data: bytes) -> str:
    extension = Path(filename).suffix.lower()
    if extension not in (".xlsx", ".csv"):
        raise ValueError("Upload an .xlsx or .csv file.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Timetable file exceeds the 256 KB size limit.")
    return extension


def _open_workbook(data: bytes) -> Workbook:
    # XLSX is a ZIP archive. Bound decompression and reject XML declarations that
    # can define entities, plus macro-enabled packages even with a renamed suffix.
    try:
        with ZipFile(BytesIO(data)) as archive:
            if sum(member.file_size for member in archive.infolist()) > _MAX_EXPANDED_BYTES:
                raise ValueError("Excel file exceeds the expanded size limit.")
            for member in archive.infolist():
                name = member.filename.lower()
                if "vbaproject" in name or name.startswith("xl/macrosheets/"):
                    raise ValueError("Excel macros are not supported.")
                # Package relationships can point to XML with nonstandard filenames.
                contents = archive.read(member).replace(b"\x00", b"")
                if b"<!DOCTYPE" in contents or b"<!ENTITY" in contents:
                    raise ValueError("Excel files with XML entities are unsupported.")
                if name == "[content_types].xml" and b"macroenabled" in contents.lower():
                    raise ValueError("Excel macros are not supported.")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Unable to read this .xlsx file.") from None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            return load_workbook(BytesIO(data), read_only=True, data_only=False, keep_links=False)
    except Exception:
        raise ValueError("Unable to read this .xlsx file.") from None


def worksheet_names(filename: str, data: bytes) -> tuple[str, ...]:
    """List Excel worksheets available to import. CSV has no worksheet choices."""
    if _check_upload(filename, data) == ".csv":
        return ()
    workbook = _open_workbook(data)
    try:
        names = tuple(sheet.title for sheet in workbook.worksheets)
    finally:
        workbook.close()
    if not names:
        raise ValueError("The Excel file contains no worksheets.")
    return names


def _excel_rows(
    workbook: Workbook, sheet_name: str | None, issues: list[str]
) -> Iterator[_FileRow]:
    names = [sheet.title for sheet in workbook.worksheets]
    if not names:
        raise ValueError("The Excel file contains no worksheets.")
    selected = sheet_name or ("Timetable" if "Timetable" in names else names[0])
    if selected not in names:
        raise ValueError("Choose a worksheet from this Excel file.")
    sheet = workbook.worksheets[names.index(selected)]
    # Ignore possibly incorrect stored dimensions, including formatting-only columns.
    sheet.reset_dimensions()
    with warnings.catch_warnings():
        # The reader can otherwise emit a warning containing a bad cell's value.
        warnings.simplefilter("ignore", UserWarning)
        try:
            for number, cells in enumerate(sheet.iter_rows(min_row=1), start=1):
                if number > 1_048_576:
                    raise ValueError("Excel worksheet exceeds the maximum row number.")
                for cell in cells:
                    if cell.data_type in ("f", "e"):
                        problem = "a formula" if cell.data_type == "f" else "an Excel error"
                        issues.append(f"Row {number}: cell {cell.coordinate} contains {problem}.")
                yield number, tuple(cell.value for cell in cells)
        except Exception:
            raise ValueError("Unable to read this Excel worksheet.") from None


def _csv_rows(data: bytes, issues: list[str]) -> Iterator[_FileRow]:
    try:
        contents = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("CSV must be encoded as UTF-8.") from None
    reader = csv.reader(StringIO(contents, newline=""), strict=True)
    while True:
        number = reader.line_num + 1
        try:
            row = next(reader)
        except StopIteration:
            return
        except csv.Error:
            issues.append(f"Row {number}: invalid CSV formatting.")
            return
        yield number, tuple(row)


def _blank(value: object) -> bool:
    return value is None or value == ""


def _parse_time(value: object) -> time | None:
    if isinstance(value, time):
        return value if value.second == value.microsecond == 0 and value.tzinfo is None else None
    if isinstance(value, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", value):
        try:
            return time.fromisoformat(value)
        except ValueError:
            return None
    return None


def _parse_periods(value: object) -> int | None:
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        try:
            value = int(value)
        except ValueError:
            return None
    if type(value) is float and value.is_integer():
        value = int(value)
    if type(value) is int and 1 <= value <= _MAX_EXACT_PERIODS:
        return value
    return None


def _parse_rows(rows: Iterator[_FileRow], issues: list[str]) -> list[TimetableRow]:
    _, header = next(rows, (1, ()))
    headings = tuple(value for value in header if not _blank(value))
    if (
        len(headings) != len(COLUMNS)
        or set(headings) != set(COLUMNS)
        or tuple(header[: len(COLUMNS)]) != headings
    ):
        issues.append(f"Row 1: expected these columns exactly once: {', '.join(COLUMNS)}.")
        raise SpreadsheetValidationError(issues)
    indices = [headings.index(column) for column in COLUMNS]
    result: list[TimetableRow] = []
    intervals: dict[str, list[tuple[time, time, int, str, str]]] = {}
    for number, raw in rows:
        if all(_blank(value) for value in raw):
            continue
        if any(not _blank(value) for value in raw[len(COLUMNS) :]):
            issues.append(f"Row {number}: unexpected cells after the six template columns.")
        values = raw + (None,) * max(0, len(COLUMNS) - len(raw))
        name, kind, day, start_text, end_text, raw_periods = (values[i] for i in indices)
        valid_name = name.strip() if isinstance(name, str) else ""
        if not valid_name:
            issues.append(f"Row {number}: enter a subject name.")
        if kind not in ("theory", "lab"):
            issues.append(f"Row {number}: kind {kind!r} isn't recognised - use theory or lab.")
        if day not in WEEKDAYS:
            issues.append(f"Row {number}: day {day!r} isn't recognised - use Monday to Sunday.")
        start = _parse_time(start_text)
        end = _parse_time(end_text)
        if start is None:
            issues.append(f"Row {number}: enter a valid start time as HH:MM (24-hour time).")
        if end is None:
            issues.append(f"Row {number}: enter a valid end time as HH:MM (24-hour time).")
        if start is not None and end is not None:
            if start >= end:
                issues.append(f"Row {number}: end time must be later than start time.")
            elif isinstance(day, str) and day in WEEKDAYS:
                intervals.setdefault(day, []).append((start, end, number, valid_name, str(kind)))
        periods = _parse_periods(raw_periods)
        if periods is None:
            issues.append(
                f"Row {number}: periods must be a positive whole number in the editor's range."
            )
        if (
            valid_name
            and isinstance(kind, str)
            and kind in ("theory", "lab")
            and isinstance(day, str)
            and day in WEEKDAYS
            and start is not None
            and end is not None
            and start < end
            and periods is not None
        ):
            result.append(
                (
                    valid_name,
                    kind,
                    day,
                    start.isoformat(timespec="minutes"),
                    end.isoformat(timespec="minutes"),
                    periods,
                )
            )
    for day_intervals in intervals.values():
        seen: dict[tuple[str, str, time], int] = {}
        latest_end: time | None = None
        latest_row = 0
        ordered = sorted(day_intervals, key=lambda item: (item[0], item[2]))
        for start, end, number, name, kind in ordered:
            key = name, kind, start
            if key in seen and name and kind in ("theory", "lab"):
                issues.append(f"Row {number}: duplicate slot (row {seen[key]}).")
            elif latest_end is not None and start < latest_end:
                issues.append(f"Row {number}: overlaps row {latest_row} on the same weekday.")
            seen.setdefault(key, number)
            if latest_end is None or end > latest_end:
                latest_end, latest_row = end, number
    if not result and not issues:
        issues.append("Row 2: add at least one weekly class.")
    if issues:
        raise SpreadsheetValidationError(issues)
    return result


def parse_timetable_rows(
    filename: str, data: bytes, *, sheet_name: str | None = None
) -> list[TimetableRow]:
    """Return validated manual-editor rows, or report all errors without applying anything."""
    issues: list[str] = []
    if _check_upload(filename, data) == ".csv":
        return _parse_rows(_csv_rows(data, issues), issues)
    workbook = _open_workbook(data)
    try:
        return _parse_rows(_excel_rows(workbook, sheet_name, issues), issues)
    finally:
        workbook.close()
