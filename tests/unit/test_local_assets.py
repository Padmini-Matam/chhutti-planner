"""Ensure application code and bundled assets do not reference remote assets."""

import re
from importlib.resources import files
from pathlib import Path

from chhutti.ui.theme import _font_face


def test_no_external_asset_urls() -> None:
    """Reject remote asset URLs while allowing licence attribution links."""
    root = Path(__file__).resolve().parents[2]
    asset_url = re.compile(
        rb"https?://[^\s\"'<>)]*\.(?:woff2?|ttf|otf|css|js|svg|png|jpe?g|webp)(?:[?\#][^\s\"'<>)]*)?",
        re.IGNORECASE,
    )
    asset_reference = re.compile(
        rb"(?:src\s*=\s*['\"]|url\(\s*['\"]?|@import\s+['\"])https?://", re.IGNORECASE
    )
    for directory in (root / "src",):
        for path in directory.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                content = path.read_bytes()
                assert not asset_url.search(content) and not asset_reference.search(content), str(
                    path
                )


def test_packaged_fonts_and_licences_are_readable() -> None:
    """The same resource lookup must work in installed distributions."""
    fonts = files("chhutti.ui").joinpath("fonts")
    for name in ("InstrumentSans", "SourceCodePro", "WixMadeforDisplay"):
        assert fonts.joinpath(f"{name}.woff2").read_bytes()[:4] == b"wOF2"
        assert b"SIL OPEN FONT LICENSE" in fonts.joinpath(f"{name}-OFL.txt").read_bytes().upper()
        assert "data:font/woff2;base64," in _font_face(name, f"{name}.woff2", "400 700")
