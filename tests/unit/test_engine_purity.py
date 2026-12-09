"""Protect the calculation package from Streamlit imports."""

import ast
from pathlib import Path

import chhutti.engine


def test_engine_has_no_streamlit_imports() -> None:
    """Scan every engine Python file for direct Streamlit imports."""
    root = Path(chhutti.engine.__file__).parent
    for path in root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                assert all(part.name.split(".")[0] != "streamlit" for part in node.names), path
            if isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] != "streamlit", path
