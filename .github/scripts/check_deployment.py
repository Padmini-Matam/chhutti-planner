"""Run the checkout app in an isolated environment with an installed Chhutti."""

from importlib.util import find_spec
from pathlib import Path
from sysconfig import get_path

from streamlit.testing.v1 import AppTest


def main() -> None:
    """Verify the Welcome screen and the origin of the imported package."""
    root = Path(__file__).resolve().parents[2]
    installed = find_spec("chhutti")
    assert installed is not None and installed.origin is not None
    assert Path(installed.origin).is_relative_to(get_path("purelib")), installed.origin

    app = AppTest.from_file(str(root / "app.py"), default_timeout=30).run()
    assert not app.exception, app.exception
    assert not app.error, app.error
    assert any("Can I take leave without falling short?" in item.value for item in app.markdown)

    loaded = find_spec("chhutti")
    assert loaded is not None and loaded.origin is not None
    assert Path(loaded.origin).resolve() == root / "src" / "chhutti" / "__init__.py"

    from chhutti.adapters.timetable_upload import parse_timetable_rows, timetable_template

    excel = parse_timetable_rows("template.xlsx", timetable_template(".xlsx"))
    csv = parse_timetable_rows("template.csv", timetable_template(".csv"))
    assert excel == csv
    assert excel[1] == ("Programming Lab", "lab", "Thursday", "14:00", "17:00", 3)


if __name__ == "__main__":
    main()
