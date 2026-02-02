from dataclasses import asdict
from typing import Any, Dict, List

from pydantic import BaseModel, Field


class FashionAnalysisResult(BaseModel):
    """
    Data model for the result of a fashion image analysis.
    """

    primary_color: List[Dict[str, str]] = Field(default_factory=list)
    shade: List[str] = Field(default_factory=list)
    fabric: List[str] = Field(default_factory=list)
    pattern: List[str] = Field(default_factory=list)
    description: str = Field(default="Fashion item")
    detailed_description: str = Field(default="Fashion item - analysis pending")
    tags: List[str] = Field(default_factory=lambda: ["fashion", "clothing"])
    colors: List[Dict[str, str]] = Field(default_factory=list)
    item_type: List[str] = Field(default_factory=lambda: ["clothing"])
    category: List[str] = Field(default_factory=lambda: ["clothing"])
    style: List[str] = Field(default_factory=lambda: ["casual"])
    season: List[str] = Field(default_factory=lambda: ["all-season"])
    occasion: List[str] = Field(default_factory=lambda: ["casual"])
    material: List[str] = Field(default_factory=lambda: ["unknown"])
    brand: List[str] = Field(default_factory=lambda: ["unknown"])

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)
