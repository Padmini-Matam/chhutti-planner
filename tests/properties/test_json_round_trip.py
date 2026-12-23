"""A canonical backup keeps its bytes after a typed round trip."""

from datetime import datetime
from decimal import Decimal
from unicodedata import category

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from chhutti.adapters.json_files import BackupState, export_backup, import_backup


@settings(deadline=None)
@given(
    exported_at=st.datetimes(timezones=st.timezones()),
    safety_buffer=st.decimals(min_value=0, max_value=100, places=8),
    source=st.text(),
)
def test_backup_export_is_byte_stable(
    backup_state: BackupState,
    exported_at: datetime,
    safety_buffer: Decimal,
    source: str,
) -> None:
    state = backup_state.model_copy(deep=True)
    state.exported_at = exported_at
    state.leave_plans[0].safety_buffer_pp = safety_buffer
    state.snapshot.source = source

    invalid_text = any(
        category(char) in {"Cc", "Cs", "Zl", "Zp"}
        or (category(char) == "Cf" and char not in "\u200c\u200d")
        for char in source
    )
    formula = (
        source.replace("\u200c", "").replace("\u200d", "").lstrip().startswith(("=", "+", "-", "@"))
    )
    if invalid_text or formula:
        with pytest.raises(ValueError, match="single.line|control|formula"):
            export_backup(state)
        return
    data = export_backup(state)
    assert export_backup(import_backup(data)) == data
