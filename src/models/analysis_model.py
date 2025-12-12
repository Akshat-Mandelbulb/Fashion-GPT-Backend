from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class FashionAnalysisResult:
    """
    Data model for the result of a fashion image analysis.
    """

    description: str = "Fashion item"
    detailed_description: str = "Fashion item - analysis pending"
    tags: List[str] = field(default_factory=lambda: ["fashion", "clothing"])
    colors: List[str] = field(default_factory=list)
    item_type: str = "clothing"
    category: str = "clothing"
    style: str = "casual"
    season: str = "all-season"
    occasion: str = "casual"
    material: str = "unknown"
    brand: str = "unknown"
    primary_color: str = ""
    shade: str = "medium"
    fabric: str = "unknown"
    pattern: str = "unknown"

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FashionMetadata:
    """
    Data model for extracted fashion metadata.
    """

    item_type: str
    category: str
    style: str
    season: str
    occasion: str
    material: str
    brand: str
    primary_color: str
    shade: str
    fabric: str
    pattern: str

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)
