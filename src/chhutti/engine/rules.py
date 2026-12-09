"""Pure helpers for applying and constructing attendance rules."""

from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Context, Decimal, localcontext
from fractions import Fraction
from math import ceil, floor
from typing import Literal

from chhutti.engine.models import RulePack

_ROUNDING_MODES = {"floor": ROUND_FLOOR, "ceil": ROUND_CEILING, "half_up": ROUND_HALF_UP}


def occurrence_weight(rule_pack: RulePack, periods: int) -> int:
    """Weight a scheduled class using its own period count and the policy's counting mode."""
    return periods if rule_pack.counting.mode == "periods" else 1


def threshold_for_kind(rule_pack: RulePack, kind: Literal["theory", "lab"]) -> Decimal | None:
    """Return the kind's threshold, or None if aggregate scope has no such check.

    The overall threshold for aggregate scope is thresholds.aggregate_pct.
    """
    if kind == "theory":
        return rule_pack.thresholds.theory_pct
    return rule_pack.thresholds.lab_pct


def round_for_eligibility(
    percentage: Decimal | Fraction, mode: Literal["exact", "floor", "ceil", "half_up"], digits: int
) -> Decimal:
    """Apply the eligibility rule, supporting ratios without intermediate rounding.

    Exact-mode ratios are represented as Decimals for reporting. Compare the original
    ratio when checking exact eligibility.
    """
    if isinstance(percentage, Fraction):
        if mode == "exact":
            return Context(prec=34).divide(Decimal(percentage.numerator), percentage.denominator)
        scaled = percentage * 10**digits
        if mode == "floor":
            units = floor(scaled)
        elif mode == "ceil":
            units = ceil(scaled)
        else:
            units = floor(abs(scaled) + Fraction(1, 2))
            if scaled < 0:
                units = -units
        sign, coefficient, _ = Decimal(units).as_tuple()
        return Decimal((sign, coefficient, -digits))

    if mode == "exact":
        return percentage

    quantum = Decimal((0, (1,), -digits))
    with localcontext() as context:
        # Leave room for the fractional digits and a carry into a new leading digit.
        context.prec = max(1, percentage.adjusted() + digits + 2)
        return percentage.quantize(quantum, rounding=_ROUNDING_MODES[mode])


def unverified_items(rule_pack: RulePack) -> list[str]:
    """Return the rule uncertainties that need to be shown to the student."""
    items: list[str] = []
    if rule_pack.status in ("draft", "illustrative"):
        items.append(f"Rule pack status is {rule_pack.status}.")
    if not rule_pack.rounding.confirmed:
        items.append("Eligibility rounding is unconfirmed.")
    if not rule_pack.od.cap_basis_confirmed:
        items.append("The OD cap basis is unconfirmed.")
    items.extend(f"Assumption: {assumption}" for assumption in rule_pack.assumptions)
    items.extend(
        f"Source {source.kind}: {source.note}"
        for source in rule_pack.sources
        if source.kind != "official"
    )
    return items


def build_custom_rule_pack(
    *,
    minimum_pct: Decimal | int | str | float,
    scope: Literal["aggregate", "per_subject"],
    lab_periods: int,
    condonation_minimum_pct: Decimal | int | str | float | None = None,
    condonation_fee_inr: int | None = None,
    od_enabled: bool = False,
) -> RulePack:
    """Validate form values as a custom rule pack with a single normal minimum."""
    if isinstance(minimum_pct, float):
        minimum_pct = Decimal(str(minimum_pct))
    if isinstance(condonation_minimum_pct, float):
        condonation_minimum_pct = Decimal(str(condonation_minimum_pct))

    thresholds = (
        {"aggregate_pct": minimum_pct}
        if scope == "aggregate"
        else {"theory_pct": minimum_pct, "lab_pct": minimum_pct}
    )
    return RulePack.model_validate(
        {
            "schema_version": 1,
            "id": "custom",
            "version": 1,
            "label": "Custom attendance rules",
            "status": "custom",
            "sources": [],
            "scope": scope,
            "thresholds": thresholds,
            "counting": {
                "mode": "periods",
                "default_theory_periods": 1,
                "default_lab_periods": lab_periods,
            },
            "rounding": {"eligibility": "exact", "digits": 0, "display_digits": 2},
            "condonation": {
                "enabled": condonation_minimum_pct is not None,
                "minimum_pct": condonation_minimum_pct,
                "fee_inr": condonation_fee_inr,
            },
            "od": {"enabled": od_enabled},
            "cutoff": {},
        }
    )
