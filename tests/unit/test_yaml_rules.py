"""Tests for rule-pack YAML loading and validation."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Literal

import pytest

from chhutti.adapters.yaml_rules import MAX_RULE_PACK_BYTES, load_rule_pack

PACK_DIR = Path(__file__).resolve().parents[2] / "rule_packs"


@pytest.mark.parametrize(
    ("pack_id", "status", "scope"),
    [
        ("stanley-ou-2023", "draft", "aggregate"),
        ("per-subject-example", "illustrative", "per_subject"),
    ],
)
def test_load_presets(
    pack_id: str, status: str, scope: Literal["aggregate", "per_subject"]
) -> None:
    pack = load_rule_pack(PACK_DIR / f"{pack_id}.yaml")

    assert (pack.id, pack.status, pack.scope) == (pack_id, status, scope)
    assert pack.assumptions


def test_unknown_nested_key_names_the_field() -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"  aggregate_pct: 75", b"  aggregate_pct: 75\n  extra_pct: 75")

    with pytest.raises(ValueError, match=r"thresholds\.extra_pct: Extra inputs"):
        load_rule_pack(BytesIO(contents))


def test_python_object_tag_is_rejected() -> None:
    with pytest.raises(ValueError, match="Invalid rule pack YAML.*constructor"):
        load_rule_pack(BytesIO(b"!!python/object:builtins.object {}"))


def test_yaml_float_is_converted_to_decimal() -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"aggregate_pct: 75", b"aggregate_pct: 72.5")

    threshold = load_rule_pack(BytesIO(contents)).thresholds.aggregate_pct

    assert isinstance(threshold, Decimal)
    assert threshold == Decimal("72.5")


def test_file_size_limit(tmp_path: Path) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    padded = contents.ljust(MAX_RULE_PACK_BYTES, b" ")
    path = tmp_path / "rule.yaml"
    path.write_bytes(padded)
    assert load_rule_pack(path).id == "stanley-ou-2023"

    path.write_bytes(padded + b" ")
    with pytest.raises(ValueError, match="64 KB"):
        load_rule_pack(path)
