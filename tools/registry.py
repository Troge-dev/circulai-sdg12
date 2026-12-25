# Tool registry with Pydantic input validation.

from dataclasses import dataclass
from typing import Callable, Literal

from pydantic import BaseModel, ConfigDict, Field

from tools.retrieval import search_sdg_policy
from tools.waste_audit import (
    calculate_waste_impact,
    recommend_5r_interventions,
    score_circularity_readiness,
)


# Wraps a tool description, strict input schema, and Python function.
@dataclass(frozen=True)
class Tool:
    description: str
    inputs: type[BaseModel]
    run: Callable

    def declaration(self, name: str) -> dict:
        schema = dict(self.inputs.model_json_schema())
        schema.pop("additionalProperties", None)
        return {
            "name": name,
            "description": self.description,
            "parameters": schema,
        }


# Input fields for search_sdg_policy.
class SearchPolicyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, description="Topic, SDG target, or Philippine law rule to search.")
    collection: Literal["all", "un_sdg", "circular_framework", "ph_policy"] = "all"


# Input fields for calculate_waste_impact.
class WasteImpactInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stream_name: str = Field(min_length=2, description="Name of waste stream, e.g., Single-use PET cups.")
    daily_units: float = Field(gt=0)
    unit_weight_grams: float = Field(gt=0)
    unit_cost_php: float = Field(ge=0)
    operating_days_per_year: int = Field(gt=0, le=366)
    diversion_rate_pct: float = Field(gt=0, le=100)
    material_category: Literal[
        "plastic_packaging", "food_organics", "paper_cardboard", "general_residual"
    ] = "plastic_packaging"


# Input fields for score_circularity_readiness.
class ReadinessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    setting: Literal["sme_cafe", "university_campus"] = "sme_cafe"
    segregation_at_source: bool
    tracks_waste_weights: bool
    reusable_or_refill_option: bool
    mrf_or_pro_partnership: bool
    publishes_sustainability_log: bool


# Input fields for recommend_5r_interventions.
class InterventionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    setting: Literal["sme_cafe", "university_campus"] = "sme_cafe"
    material_category: Literal["plastic_packaging", "food_organics", "paper_cardboard"] = "plastic_packaging"


TOOLS: dict[str, Tool] = {
    "search_sdg_policy": Tool(
        description="Search official UN SDG 12 reports/targets, Ellen MacArthur circular economy brief, and Philippine RA 9003 / DENR DAO 2023-02 documents.",
        inputs=SearchPolicyInput,
        run=search_sdg_policy,
    ),
    "calculate_waste_impact": Tool(
        description="Compute exact annual kg diverted, PHP cost avoided, and CO2e proxy using Decimal arithmetic.",
        inputs=WasteImpactInput,
        run=calculate_waste_impact,
    ),
    "score_circularity_readiness": Tool(
        description="Score an SME/cafe or university campus facility (0-100) on 5 SDG 12 and RA 9003/11898 criteria.",
        inputs=ReadinessInput,
        run=score_circularity_readiness,
    ),
    "recommend_5r_interventions": Tool(
        description="Return prioritized 5R circularity actions tailored to an SME/cafe or university campus.",
        inputs=InterventionInput,
        run=recommend_5r_interventions,
    ),
}
