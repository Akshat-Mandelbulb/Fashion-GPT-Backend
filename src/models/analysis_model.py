from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class FashionAnalysisResult:
    """
    Data model for the result of a fashion image analysis.
    """
    description: str
    detailed_description: str
    tags: List[str] = field(default_factory=list)
    colors: List[str] = field(default_factory=list)
    item_type: str = "clothing"
    category: str = "clothing"
    style: str = "casual"
    season: str = "all-season"
    occasion: str = "casual"
    material: str = "unknown"
    brand: str = "unknown"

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

    def model_to_dict(self) -> Dict[str, Any]:
        return asdict(self)
