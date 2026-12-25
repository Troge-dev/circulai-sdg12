# Waste impact calculator, readiness scorer, and 5R recommendation tools.
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

CO2_FACTORS = {
    "plastic_packaging": Decimal("1.80"),
    "food_organics": Decimal("0.90"),
    "paper_cardboard": Decimal("1.10"),
    "general_residual": Decimal("1.00"),
}

PLAYBOOKS = {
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


# Rounds a Decimal value to two decimal places.
def _q2(val: Decimal) -> str:
    return str(val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# Computes exact annual waste diverted, PHP savings, and CO2e proxy.
def calculate_waste_impact(
    stream_name: str,
    daily_units: float,
    unit_weight_grams: float,
    unit_cost_php: float,
    operating_days_per_year: int,
    diversion_rate_pct: float,
    material_category: str = "plastic_packaging",
) -> dict[str, Any]:
    if not stream_name.strip():
        raise ValueError("stream_name is required.")
    try:
        d_units = Decimal(str(daily_units))
        d_grams = Decimal(str(unit_weight_grams))
        d_cost = Decimal(str(unit_cost_php))
        d_days = Decimal(str(operating_days_per_year))
        d_rate = Decimal(str(diversion_rate_pct))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Numeric waste audit inputs are required.") from exc

    if not all(v.is_finite() for v in (d_units, d_grams, d_cost, d_days, d_rate)):
        raise ValueError("Waste audit inputs must be finite numbers.")
    if d_units <= 0 or d_grams <= 0 or d_cost < 0 or not (0 < d_days <= 366) or not (0 < d_rate <= 100):
        raise ValueError("Waste audit values are outside valid bounds.")

    annual_units = d_units * d_days
    annual_baseline_kg = (annual_units * d_grams) / Decimal("1000")
    ratio = d_rate / Decimal("100")
    annual_diverted_kg = annual_baseline_kg * ratio
    factor = CO2_FACTORS.get(material_category, Decimal("1.00"))

    return {
        "stream_name": stream_name.strip(),
        "material_category": material_category,
        "annual_units_baseline": str(int(annual_units.quantize(Decimal("1"), rounding=ROUND_HALF_UP))),
        "annual_baseline_kg": _q2(annual_baseline_kg),
        "annual_diverted_kg": _q2(annual_diverted_kg),
        "annual_remaining_kg": _q2(annual_baseline_kg - annual_diverted_kg),
        "gross_material_spend_avoided_php": _q2(annual_units * d_cost * ratio),
        "est_co2e_avoided_kg": _q2(annual_diverted_kg * factor),
        "co2e_note": f"Conservative proxy factor {factor} kg CO2e/kg; excludes reusable capex.",
        "sdg12_targets": ["Target 12.5", "Indicator 12.5.1"],
    }


# Scores circularity practices from 0 to 100 and lists missing gaps.
def score_circularity_readiness(
    setting: str,
    segregation_at_source: bool,
    tracks_waste_weights: bool,
    reusable_or_refill_option: bool,
    mrf_or_pro_partnership: bool,
    publishes_sustainability_log: bool,
) -> dict[str, Any]:
    criteria = [
        ("Segregation at Source (RA 9003 Sec. 21)", segregation_at_source, 25),
        ("Daily Waste Weight Tracking (SDG 12.5.1)", tracks_waste_weights, 20),
        ("Reuse / Refill Option (EMF Inner Loop)", reusable_or_refill_option, 25),
        ("MRF / PRO Recovery Partner (RA 9003 & RA 11898)", mrf_or_pro_partnership, 15),
        ("Sustainability Reporting Cycle (SDG 12.6)", publishes_sustainability_log, 15),
    ]
    score = sum(pts for _, met, pts in criteria if met)
    tier = "Circular Leader" if score >= 80 else "Transitional" if score >= 50 else "Linear Baseline"
    return {
        "setting": setting,
        "readiness_score": score,
        "max_score": 100,
        "maturity_tier": tier,
        "priority_gaps": [label for label, met, _ in criteria if not met],
    }


# Returns 5R waste reduction steps tailored to an SME/cafe or campus.
def recommend_5r_interventions(setting: str, material_category: str) -> dict[str, Any]:
    selected = PLAYBOOKS.get(material_category, PLAYBOOKS["plastic_packaging"])
    actions = selected["university_campus"] if setting == "university_campus" else selected["sme_cafe"]
    return {
        "setting": setting,
        "material_category": material_category,
        "sdg_target": selected["sdg_target"],
        "ph_policy": selected["ph_policy"],
        "prioritized_actions": actions,
    }
