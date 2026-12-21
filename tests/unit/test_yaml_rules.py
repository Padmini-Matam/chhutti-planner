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


def test_osmania_be_2018_draft_policy() -> None:
    pack = load_rule_pack(PACK_DIR / "osmania-be-2018.yaml")

    assert pack.id == "osmania-be-2018"
    assert pack.schema_version == pack.version == 1
    assert pack.status == "draft"
    assert pack.scope == "aggregate"
    assert pack.thresholds.aggregate_pct == Decimal("75")  # Clause 3.2.
    assert pack.thresholds.theory_pct is None
    assert pack.thresholds.lab_pct is None

    assert pack.condonation.enabled
    assert pack.condonation.minimum_pct == Decimal("75") - Decimal("10")  # Clause 3.3(a).
    assert pack.condonation.grounds == ("medical",)
    assert pack.condonation.fee_inr == 1000  # Clause 3.4.
    assert pack.condonation.requires_approval
    assert pack.condonation.requires_certificate

    assert pack.counting.mode == "periods"
    assert pack.counting.default_theory_periods == pack.counting.default_lab_periods == 1
    assert pack.rounding.eligibility == "exact"
    assert pack.rounding.digits == 0
    assert pack.rounding.display_digits == 2
    assert not pack.rounding.confirmed
    assert not pack.od.enabled
    assert pack.od.treatment == "exclude_denominator"
    assert pack.od.requires_prior_approval
    assert pack.od.max_weeks_per_semester is None
    assert pack.od.cap_basis == "calendar_days"
    assert not pack.od.cap_basis_confirmed
    assert pack.cutoff.source == "semester.exam_cutoff_date"
    assert pack.cutoff.inclusive

    placeholder_label = (
        "Not stated in the policy; conservative placeholder, confirm with the college"
    )
    for path in (
        "counting.mode",
        "counting.default_theory_periods",
        "counting.default_lab_periods",
        "rounding.eligibility",
        "rounding.digits",
        "rounding.display_digits",
        "rounding.confirmed",
        "od.enabled",
        "od.treatment",
        "od.requires_prior_approval",
        "od.max_weeks_per_semester",
        "od.cap_basis",
        "od.cap_basis_confirmed",
        "cutoff.source",
        "cutoff.inclusive",
    ):
        assert any(path in note and placeholder_label in note for note in pack.assumptions), path

    assert any("3.3(b)" in note and "60%" in note for note in pack.assumptions)
    assert any("3.5" in note and "degree-wide" in note for note in pack.assumptions)

    official_url = (
        "https://www.osmania.ac.in/Syllabus_2019/EngineeringNew/"
        "BE-12-Rules_and_regulations-2018-19.pdf#page=4"
    )
    official_notes = [
        source.note
        for source in pack.sources
        if source.kind == "official" and source.url == official_url
    ]
    for clause, field in (
        ("3.2", "thresholds.aggregate_pct"),
        ("3.6", "scope = aggregate"),
        ("3.6", "thresholds.theory_pct"),
        ("3.6", "thresholds.lab_pct"),
        ("3.3(a)", "condonation.enabled"),
        ("3.3(a)", "condonation.minimum_pct"),
        ("3.3(a)", "condonation.grounds"),
        ("3.3(a)", "condonation.requires_approval"),
        ("3.3(a)", "condonation.requires_certificate"),
        ("3.4", "condonation.fee_inr"),
        ("3.3(b)", "15%"),
        ("3.5", "four weeks"),
    ):
        assert any(clause in note and field in note for note in official_notes), (clause, field)


def test_unknown_nested_key_names_the_field() -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"  aggregate_pct: 75", b"  aggregate_pct: 75\n  extra_pct: 75")

    with pytest.raises(ValueError, match=r"thresholds\.extra_pct: Extra inputs"):
        load_rule_pack(BytesIO(contents))


@pytest.mark.parametrize(
    ("original", "duplicate", "key"),
    [
        (b"aggregate_pct: 75", b"aggregate_pct: 75\n  aggregate_pct: 65", "aggregate_pct"),
        (b"kind: interview", b"kind: interview\n    kind: official", "kind"),
        (b"schema_version: 1", b"schema_version: 1\nschema_version: 2", "schema_version"),
        (b"aggregate_pct: 75", b"<<: {aggregate_pct: 75, aggregate_pct: 65}", "aggregate_pct"),
    ],
)
def test_duplicate_mapping_key_names_the_key(original: bytes, duplicate: bytes, key: str) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes().replace(original, duplicate)

    with pytest.raises(ValueError, match=rf"found duplicate key '{key}'"):
        load_rule_pack(BytesIO(contents))


def test_explicit_key_can_override_a_merged_default() -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(
        b"aggregate_pct: 75", b"<<: {aggregate_pct: 65}\n  aggregate_pct: 75"
    )

    assert load_rule_pack(BytesIO(contents)).thresholds.aggregate_pct == Decimal("75")


def test_python_object_tag_is_rejected() -> None:
    with pytest.raises(ValueError, match="Invalid rule pack YAML.*constructor"):
        load_rule_pack(BytesIO(b"!!python/object:builtins.object {}"))


@pytest.mark.parametrize(
    ("scalar", "expected"),
    [
        (b"72.5", "72.5"),
        (b"74.99", "74.99"),
        (b"1:14.99", "74.99"),
    ],
)
def test_yaml_float_is_converted_to_exact_decimal(scalar: bytes, expected: str) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"aggregate_pct: 75", b"aggregate_pct: " + scalar)

    threshold = load_rule_pack(BytesIO(contents)).thresholds.aggregate_pct

    assert isinstance(threshold, Decimal)
    assert threshold == Decimal(expected)


@pytest.mark.parametrize("scalar", [b"74.999999999999999", b"1:14.999999999999999"])
def test_overprecision_yaml_threshold_is_rejected_without_rounding(scalar: bytes) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"aggregate_pct: 75", b"aggregate_pct: " + scalar)

    with pytest.raises(ValueError, match=r"thresholds\.aggregate_pct: .*2 decimal places"):
        load_rule_pack(BytesIO(contents))


@pytest.mark.parametrize("scalar", [b".nan", b".inf", b"-.inf"])
def test_nonfinite_yaml_float_is_rejected(scalar: bytes) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    contents = contents.replace(b"aggregate_pct: 75", b"aggregate_pct: " + scalar)

    with pytest.raises(ValueError, match="Invalid rule pack YAML: expected a finite decimal"):
        load_rule_pack(BytesIO(contents))


def test_file_size_limit(tmp_path: Path) -> None:
    contents = (PACK_DIR / "stanley-ou-2023.yaml").read_bytes()
    padded = contents.ljust(MAX_RULE_PACK_BYTES, b" ")
    path = tmp_path / "rule.yaml"
    path.write_bytes(padded)
    assert load_rule_pack(path).id == "stanley-ou-2023"

    path.write_bytes(padded + b" ")
    with pytest.raises(ValueError, match="64 KB"):
        load_rule_pack(path)
