"""Ensure application code and bundled assets do not reference remote assets."""

import re
from pathlib import Path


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
    for directory in (root / "src", root / "static"):
        for path in directory.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                content = path.read_bytes()
                assert not asset_url.search(content) and not asset_reference.search(content), str(
                    path
                )
