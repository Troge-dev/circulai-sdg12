"""Deterministic Decimal waste audit, circularity readiness, and 5R recommendation tools."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


def _to_decimal(value: Any, name: str, *, allow_zero: bool = False) -> Decimal:
    """Strictly parse finite numeric values; reject missing, NaN, Inf, or invalid negatives."""
    if value is None or isinstance(value, bool):
        raise ValueError(f"Missing or invalid numeric value for '{name}'.")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"'{name}' must be numeric.") from exc
    if not dec.is_finite():
        raise ValueError(f"'{name}' must be finite.")
    if allow_zero and dec < Decimal("0"):
        raise ValueError(f"'{name}' cannot be negative.")
    if not allow_zero and dec <= Decimal("0"):
        raise ValueError(f"'{name}' must be greater than zero.")
    return dec


def _q2(val: Decimal) -> str:
    return str(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calculate_waste_impact(
    stream_name: str,
    daily_units: float,
    unit_weight_grams: float,
    unit_cost_php: float,
    operating_days_per_year: int,
    diversion_rate_pct: float,
    material_category: str = "plastic_packaging",
) -> dict[str, Any]:
    """Calculate exact annual kg diverted, PHP savings, and CO2e proxy using Decimal arithmetic."""
    if not stream_name.strip():
        raise ValueError("stream_name is required.")

    d_units = _to_decimal(daily_units, "daily_units")
    d_grams = _to_decimal(unit_weight_grams, "unit_weight_grams")
    d_cost = _to_decimal(unit_cost_php, "unit_cost_php", allow_zero=True)
    d_days = _to_decimal(operating_days_per_year, "operating_days_per_year")
    d_rate = _to_decimal(diversion_rate_pct, "diversion_rate_pct")

    if d_days > Decimal("366"):
        raise ValueError("operating_days_per_year cannot exceed 366.")
    if d_rate > Decimal("100"):
        raise ValueError("diversion_rate_pct must be between 0 and 100.")

    annual_units = d_units * d_days
    annual_baseline_kg = (annual_units * d_grams) / Decimal("1000")
    ratio = d_rate / Decimal("100")
    annual_diverted_kg = annual_baseline_kg * ratio
    annual_remaining_kg = annual_baseline_kg - annual_diverted_kg
    gross_savings_php = annual_units * d_cost * ratio

    co2_factors = {
        "plastic_packaging": Decimal("1.80"),
        "food_organics": Decimal("0.90"),
        "paper_cardboard": Decimal("1.10"),
        "general_residual": Decimal("1.00"),
    }
    factor = co2_factors.get(material_category, Decimal("1.00"))

    return {
        "stream_name": stream_name.strip(),
        "material_category": material_category,
        "annual_units_baseline": str(int(annual_units.quantize(Decimal("1"), rounding=ROUND_HALF_UP))),
        "annual_baseline_kg": _q2(annual_baseline_kg),
        "annual_diverted_kg": _q2(annual_diverted_kg),
        "annual_remaining_kg": _q2(annual_remaining_kg),
        "gross_material_spend_avoided_php": _q2(gross_savings_php),
        "est_co2e_avoided_kg": _q2(annual_diverted_kg * factor),
        "co2e_note": f"Conservative proxy factor {factor} kg CO2e/kg; excludes reusable capex.",
        "sdg12_targets": ["Target 12.5", "Indicator 12.5.1"],
    }


def score_circularity_readiness(
    setting: str,
    segregation_at_source: bool,
    tracks_waste_weights: bool,
    reusable_or_refill_option: bool,
    mrf_or_pro_partnership: bool,
    publishes_sustainability_log: bool,
) -> dict[str, Any]:
    """Score SME or campus operational alignment with SDG 12 and RA 9003/11898 (0-100)."""
    criteria = [
        ("Segregation at Source (RA 9003 Sec. 21)", segregation_at_source, 25),
        ("Daily Waste Weight Tracking (SDG 12.5.1)", tracks_waste_weights, 20),
        ("Reuse / Refill Option (EMF Inner Loop)", reusable_or_refill_option, 25),
        ("MRF / PRO Recovery Partner (RA 9003 & RA 11898)", mrf_or_pro_partnership, 15),
        ("Sustainability Reporting Cycle (SDG 12.6)", publishes_sustainability_log, 15),
    ]
    score = sum(pts for _, met, pts in criteria if met)
    gaps = [label for label, met, _ in criteria if not met]
    tier = "Circular Leader" if score >= 80 else "Transitional" if score >= 50 else "Linear Baseline"
    return {
        "setting": setting,
        "readiness_score": score,
        "max_score": 100,
        "maturity_tier": tier,
        "priority_gaps": gaps,
    }


def recommend_5r_interventions(setting: str, material_category: str) -> dict[str, Any]:
    """Return prioritized 5R interventions tailored to an SME/cafe or university campus."""
    playbooks = {
        "plastic_packaging": {
            "sdg_target": "Target 12.5 & Indicator 12.5.1",
            "ph_policy": "RA 9003 (Source Segregation) + RA 11898 / DAO 2023-02 (EPR Plastic Recovery)",
            "sme_cafe": [
                "Refuse: Eliminate automatic plastic straws, stirrers, and secondary cup bags.",
                "Reuse: Offer a BYO tumbler discount and switch dine-in orders to ceramic/glassware.",
                "Recycle: Rinse, dry, and sort PET/PP cups for accredited junkshop or MRF collection.",
            ],
            "university_campus": [
                "Refuse: Phase out single-use plastic bags and cutlery across campus canteen stalls.",
                "Reuse: Launch a returnable tumbler/container deposit system across student centers.",
                "Recycle: Place clearly labeled PET, biodegradable, and residual bins linked to the campus MRF.",
            ],
        },
        "food_organics": {
            "sdg_target": "Target 12.3 (Halve Food Waste) & Target 12.5",
            "ph_policy": "RA 9003 Sec. 21 (Mandatory Biodegradable Segregation & Composting)",
            "sme_cafe": [
                "Reduce: Log daily prep trimmings and end-of-day pastry surplus by weight.",
                "Repurpose: Route spent coffee grounds to local urban gardens or mushroom growers.",
                "Recover: Keep wet food scraps strictly separated from dry recyclables for composting.",
            ],
            "university_campus": [
                "Reduce: Offer half-rice and flexible portion sizes in campus canteens to cut plate waste.",
                "Reuse/Redistribute: Establish safe surplus sharing for campus events and cafeterias.",
                "Recover: Channel canteen kitchen organics to campus vermicomposting or biodigester units.",
            ],
        },
        "paper_cardboard": {
            "sdg_target": "Target 12.2 (Resource Efficiency) & Target 12.5",
            "ph_policy": "RA 9003 & SDG 12.7 (Sustainable Procurement)",
            "sme_cafe": [
                "Refuse: Default to digital receipts and drop unnecessary double paper cup sleeves.",
                "Reuse: Reuse clean supplier corrugated boxes for back-of-house inventory storage.",
                "Recycle: Keep uncontaminated cardboard dry and flattened for MRF or baler pickup.",
            ],
            "university_campus": [
                "Reduce: Require double-sided default printing and digital lab/assignment submissions.",
                "Reuse: Place one-side-printed scratch paper trays in computer labs and faculty offices.",
                "Recycle: Schedule monthly office paper recovery with the campus MRF.",
            ],
        },
    }
    selected = playbooks.get(material_category, playbooks["plastic_packaging"])
    actions = selected["university_campus"] if setting == "university_campus" else selected["sme_cafe"]
    return {
        "setting": setting,
        "material_category": material_category,
        "sdg_target": selected["sdg_target"],
        "ph_policy": selected["ph_policy"],
        "prioritized_actions": actions,
    }
