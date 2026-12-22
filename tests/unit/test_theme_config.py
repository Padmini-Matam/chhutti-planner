"""Check that Streamlit receives a single coherent local theme."""

import tomllib
from pathlib import Path


def test_single_light_theme_uses_spec_colors() -> None:
    """No alternate theme can be selected through Streamlit's theme switcher."""
    path = Path(__file__).resolve().parents[2] / ".streamlit" / "config.toml"
    theme = tomllib.loads(path.read_text(encoding="utf-8"))["theme"]
    assert theme == {
        "base": "light",
        "primaryColor": "#005C55",
        "backgroundColor": "#F7FAF8",
        "secondaryBackgroundColor": "#EBEFED",
        "textColor": "#181C1C",
        "font": "Instrument, sans-serif",
        "headingFont": "Wix, sans-serif",
        "codeFont": "SourceCode, monospace",
    }
