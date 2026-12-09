"""Tests for pure rule-pack helpers."""

from decimal import Decimal
from pathlib import Path
from typing import Literal

import pytest
from pydantic import ValidationError

from chhutti.adapters.yaml_rules import load_rule_pack
from chhutti.engine.models import RulePack
from chhutti.engine.rules import (
    build_custom_rule_pack,
    round_for_eligibility,
    threshold_for_kind,
    unverified_items,
)

PACK_DIR = Path(__file__).resolve().parents[2] / "rule_packs"


def test_per_kind_thresholds_under_aggregate_scope() -> None:
    pack = load_rule_pack(PACK_DIR / "stanley-ou-2023.yaml")
    assert pack.thresholds.aggregate_pct == Decimal("75")
    assert threshold_for_kind(pack, "theory") is None
    assert threshold_for_kind(pack, "lab") is None

    values = pack.model_dump()
    values["thresholds"].update(theory_pct=70, lab_pct=80)
    pack = RulePack.model_validate(values)
    assert threshold_for_kind(pack, "theory") == Decimal("70")
    assert threshold_for_kind(pack, "lab") == Decimal("80")


def test_per_kind_thresholds_under_per_subject_scope() -> None:
    values = load_rule_pack(PACK_DIR / "per-subject-example.yaml").model_dump()
    values["thresholds"].update(theory_pct=72, lab_pct=80)
    pack = RulePack.model_validate(values)

    assert threshold_for_kind(pack, "theory") == Decimal("72")
    assert threshold_for_kind(pack, "lab") == Decimal("80")


@pytest.mark.parametrize(
    ("raw", "mode", "digits", "expected"),
    [
        ("74.50", "half_up", 0, "75"),
        ("74.50", "floor", 0, "74"),
        ("74.99", "exact", 0, "74.99"),
        ("74.01", "ceil", 0, "75"),
        ("74.945", "half_up", 2, "74.95"),
        ("74.945", "floor", 2, "74.94"),
        ("74.941", "ceil", 2, "74.95"),
    ],
)
def test_eligibility_rounding(
    raw: str, mode: Literal["exact", "floor", "ceil", "half_up"], digits: int, expected: str
) -> None:
    assert round_for_eligibility(Decimal(raw), mode, digits) == Decimal(expected)


def test_unverified_items_for_stanley() -> None:
    pack = load_rule_pack(PACK_DIR / "stanley-ou-2023.yaml")

    assert unverified_items(pack) == [
        "Rule pack status is draft.",
        "Eligibility rounding is unconfirmed.",
        "The OD cap basis is unconfirmed.",
        *(f"Assumption: {assumption}" for assumption in pack.assumptions),
        f"Source interview: {pack.sources[1].note}",
    ]


def test_unverified_items_for_per_subject_example() -> None:
    pack = load_rule_pack(PACK_DIR / "per-subject-example.yaml")

    assert unverified_items(pack) == [
        "Rule pack status is illustrative.",
        "Eligibility rounding is unconfirmed.",
        "The OD cap basis is unconfirmed.",
        *(f"Assumption: {assumption}" for assumption in pack.assumptions),
        f"Source assumption: {pack.sources[0].note}",
    ]


def test_custom_aggregate_pack() -> None:
    pack = build_custom_rule_pack(minimum_pct=72.5, scope="aggregate", lab_periods=3)

    assert pack.status == "custom"
    assert pack.thresholds.aggregate_pct == Decimal("72.5")
    assert pack.counting.default_lab_periods == 3
    assert not pack.condonation.enabled
    assert not pack.od.enabled


def test_custom_per_subject_pack_with_exceptions() -> None:
    pack = build_custom_rule_pack(
        minimum_pct="75",
        scope="per_subject",
        lab_periods=2,
        condonation_minimum_pct=65.5,
        condonation_fee_inr=2000,
        od_enabled=True,
    )

    assert pack.status == "custom"
    assert pack.thresholds.aggregate_pct is None
    assert threshold_for_kind(pack, "theory") == Decimal("75")
    assert threshold_for_kind(pack, "lab") == Decimal("75")
    assert pack.condonation.enabled
    assert pack.condonation.minimum_pct == Decimal("65.5")
    assert pack.condonation.fee_inr == 2000
    assert pack.od.enabled


def test_custom_pack_uses_model_validation() -> None:
    with pytest.raises(ValidationError, match=r"counting\.default_lab_periods"):
        build_custom_rule_pack(minimum_pct=75, scope="aggregate", lab_periods=0)
