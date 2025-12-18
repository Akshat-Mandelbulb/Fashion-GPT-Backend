import ast
import logging
from typing import List, Optional

import httpx

from config import Config
from models.analysis_model import FashionAnalysisResult, FashionMetadata

logger = logging.getLogger(__name__)

FASHION_ANALYSIS_PROMPT = """Act as a fashion analysis API.
Analyze the provided image and return a JSON object strictly following the schema below.
Analyse dress, fashion, style, fabric, pattern, color, shade, occasion, season, material, description, tags, additional colors, brand, detailed description.
Ignore background, environment, people, and other non-fashion elements.
CRITICAL INSTRUCTION: Your response must contain ONLY the JSON object. Do not include markdown code blocks (```json), do not include bold text, and do not include any conversational filler. Start your response with { and end it with }.

{
    "PRIMARY_COLOR": [],
    "SHADE": [],
    "FABRIC_MATERIAL": [],
    "PATTERN_PRINT": [],
    "CATEGORY": [],
    "ITEM_TYPE": [],
    "STYLE": [],
    "OCCASION": [],
    "SEASON": [],
    "OCASSION": [],
    "MATERIALS": [],
    "DESCRIPTION": "",
    "TAGS": [],
    "ADDITIONAL_COLORS": [],
    "BRAND": [],
    "DETAILED_DESCRIPTION": ''
}

Field Specifications:
- PRIMARY_COLOR: Use specific names (e.g., burgundy, teal, charcoal, cream) rather than generic terms.
- SHADE: Specify if the tone is light, dark, pastel, vibrant, or muted.
- FABRIC_MATERIAL: Identify the material (e.g., silk, velvet, cotton).
- PATTERN_PRINT: Detail the design (e.g., embroidered, floral, solid).
- DESCRIPTION: Provide a technical summary of embellishments and aesthetic.
- DETAILED_DESCRIPTION: Provide overall summary of all attributes.
- NO BOLD TEXT: Ensure no values within the JSON contain bold formatting."""


class AzureVisionService:
    """Handle Azure Function-based image analysis with async support"""

    def __init__(self):
        pass

    async def analyze_fashion_image(
        self, image_url: str, custom_prompt: Optional[str] = None
    ) -> FashionAnalysisResult:
        """
        Analyze fashion image using Azure Function (sync)

        Args:
            image_url: SAS URL to the image in blob storage

        Returns:
            FashionAnalysisResult object with detailed analysis results
        """
        try:
            prompt = custom_prompt or FASHION_ANALYSIS_PROMPT

            logger.info(f"🚀 Calling Azure Function for image analysis...")
            logger.info(f"   Image URL: {image_url}")

            # Make sync HTTP POST request to Azure Function
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    Config.AZURE_FUNCTION_URL,
                    headers={"Content-Type": "application/json"},
                    json={"image_url": image_url, "prompt": prompt},
                )

                logger.info(
                    f"   Azure Function response status: {response.status_code}"
                )

                if response.status_code == 200:
                    azure_result = response.json()
                    logger.info(f"✅ Azure Function analysis completed successfully")

                    # Extract the analysis text from Azure Function response
                    analysis_text = azure_result.get("analysis", "")
                    logger.info(f"   Analysis text length: {len(analysis_text)} chars")

                    # Parse the analysis text into structured metadata
                    parsed_result = self._parse_azure_function_response(analysis_text)
                    logger.info(
                        f"   Parsed - Tags: {len(parsed_result.tags)}, Colors: {len(parsed_result.colors)}"
                    )

                    return parsed_result
                else:
                    logger.error(
                        f"❌ Azure Function returned error status: {response.status_code}"
                    )
                    return self._get_fallback_analysis()

        except Exception as e:
            logger.error(f"❌ Error calling Azure Function: {str(e)}")
            logger.error(f"   Image URL: {image_url}")
            logger.exception("Full traceback:")
            return self._get_fallback_analysis()

    def _parse_azure_function_response(
        self, analysis_text: str
    ) -> FashionAnalysisResult:
        """Parse Azure Function analysis text into structured metadata"""
        analysis_lower = analysis_text.lower()
        analysis_dict = ast.literal_eval(analysis_text)

        primary_color: List[str] = analysis_dict.get("PRIMARY_COLOR", [])
        shade: List[str] = analysis_dict.get("SHADE", [])
        fabric: List[str] = analysis_dict.get("FABRIC_MATERIAL", [])
        pattern: List[str] = analysis_dict.get("PATTERN_PRINT", [])

        if not primary_color:
            primary_color = [self._extract_first_color(analysis_text)]

        if not fabric:
            fabrics = [
                "silk",
                "cotton",
                "wool",
                "leather",
                "denim",
                "polyester",
                "linen",
                "satin",
                "velvet",
                "chiffon",
                "blend",
                "blended",
                "georgette",
                "net",
                "brocade",
            ]
            fabric = [next((f for f in fabrics if f in analysis_lower), "unknown")]

        if not pattern:
            patterns = [
                "solid",
                "floral",
                "striped",
                "paisley",
                "geometric",
                "embroidered",
                "plain",
                "printed",
                "checked",
                "polka dot",
                "abstract",
                "traditional",
            ]
            pattern = [next((p for p in patterns if p in analysis_lower), "solid")]

        # Extract item type and category
        item_types = [
            "sherwani",
            "kurta",
            "dress",
            "shirt",
            "pants",
            "jacket",
            "skirt",
            "coat",
            "sweater",
            "blouse",
            "jeans",
            "shoes",
            "bag",
            "accessory",
            "top",
            "bottom",
            "churidar",
            "saree",
            "lehenga",
            "suit",
            "blazer",
        ]
        item_type = analysis_dict["ITEM_TYPE"]

        category_map = {
            "dress": "dresses",
            "skirt": "dresses",
            "saree": "dresses",
            "lehenga": "dresses",
            "shirt": "tops",
            "blouse": "tops",
            "sweater": "tops",
            "top": "tops",
            "kurta": "tops",
            "pants": "bottoms",
            "jeans": "bottoms",
            "bottom": "bottoms",
            "churidar": "bottoms",
            "jacket": "outerwear",
            "coat": "outerwear",
            "blazer": "outerwear",
            "sherwani": "outerwear",
            "shoes": "footwear",
            "bag": "accessories",
            "accessory": "accessories",
        }
        category = analysis_dict["CATEGORY"]

        # Extract colors from analysis
        colors = self._extract_colors_from_text(
            ",".join(analysis_dict["ADDITIONAL_COLORS"])
        )

        # Extract style
        styles = [
            "traditional",
            "ethnic",
            "casual",
            "formal",
            "business",
            "sporty",
            "elegant",
            "vintage",
            "modern",
            "athletic",
            "contemporary",
            "minimalistic",
        ]
        style = analysis_dict.get("STYLE", "casual")

        # Extract season
        seasons = ["spring", "summer", "fall", "winter", "all-season"]
        season = analysis_dict.get("SEASON", "all-season")

        # Extract occasion
        occasions = [
            "wedding",
            "formal",
            "traditional",
            "cultural",
            "religious",
            "casual",
            "business",
            "party",
            "sports",
            "everyday",
            "work",
            "workout",
            "festive",
        ]
        occasion = analysis_dict.get("OCASSION", "casual")

        # Extract material
        materials = [
            "silk",
            "cotton",
            "wool",
            "leather",
            "denim",
            "polyester",
            "linen",
            "satin",
            "velvet",
            "chiffon",
            "blend",
            "blended",
        ]
        material = analysis_dict.get("MATERIALS", "unknown")

        # Extract tags from key phrases
        tags = self._extract_tags_from_analysis(analysis_text)

        brand = analysis_dict.get("BRAND", "unknown")

        # Create description (use first 250 chars of analysis)
        description = analysis_dict.get("DESCRIPTION", "")
        detailed_description = analysis_dict.get("DETAILED_DESCRIPTION", "")

        return FashionAnalysisResult(
            description=description,
            detailed_description=detailed_description,
            primary_color=primary_color,
            tags=tags,
            colors=colors,
            item_type=item_type,
            category=category,
            style=style,
            season=season,
            occasion=occasion,
            material=material,
            brand=brand,
            shade=shade,
            fabric=fabric,
            pattern=pattern,
        )

    def _extract_field(self, text: str, markers: List[str]) -> str:
        """Extract a field value after a marker"""
        for marker in markers:
            if marker in text:
                idx = text.find(marker)
                rest = text[idx + len(marker) :].strip()
                end_idx = rest.find("\n")
                if end_idx == -1:
                    end_idx = len(rest)
                value = rest[:end_idx].strip()
                value = value.strip(".,;:")
                value = value.replace("**", "").strip()
                value = value.lstrip("*").strip()
                return value.lower() if value else ""
        return ""

    def _extract_first_color(self, text: str) -> str:
        """Extract the first color mentioned in text - specific colors before generic ones"""
        # Order matters! Specific shades must come BEFORE generic colors
        color_keywords = [
            # Specific reds first (before generic "red")
            "burgundy",
            "maroon",
            "wine",
            "crimson",
            "scarlet",
            "ruby",
            # Specific blues (before generic "blue")
            "navy",
            "navy blue",
            "cobalt",
            "royal blue",
            "teal",
            "turquoise",
            "azure",
            "cerulean",
            # Specific greens (before generic "green")
            "olive",
            "emerald",
            "forest green",
            "sage",
            "mint",
            "hunter green",
            # Specific browns/neutrals
            "tan",
            "beige",
            "camel",
            "khaki",
            "taupe",
            "champagne",
            "cream",
            "ivory",
            "off-white",
            "charcoal",
            "slate",
            # Other specific shades
            "coral",
            "peach",
            "salmon",
            "lavender",
            "lilac",
            "magenta",
            "rust",
            "copper",
            "gold",
            "silver",
            "bronze",
            "rose",
            "blush",
            # Generic colors last (fallback)
            "red",
            "blue",
            "green",
            "yellow",
            "black",
            "white",
            "gray",
            "grey",
            "brown",
            "pink",
            "purple",
            "orange",
        ]
        text_lower = text.lower()
        for color in color_keywords:
            if color in text_lower:
                return color
        return ""

    def _extract_colors_from_text(self, text: str) -> List[str]:
        """Extract color mentions from analysis text - excludes generic colors if specific shades found"""
        specific_shades = {
            "red": [
                "burgundy",
                "maroon",
                "wine",
                "crimson",
                "scarlet",
                "ruby",
                "rust",
                "coral",
            ],
            "blue": [
                "navy",
                "cobalt",
                "royal blue",
                "teal",
                "turquoise",
                "azure",
                "cerulean",
                "denim",
            ],
            "green": [
                "olive",
                "emerald",
                "sage",
                "mint",
                "hunter green",
                "forest green",
                "teal",
            ],
            "brown": [
                "tan",
                "beige",
                "camel",
                "khaki",
                "taupe",
                "chocolate",
                "coffee",
                "rust",
                "copper",
                "bronze",
            ],
            "gray": ["charcoal", "slate", "silver", "ash"],
            "grey": ["charcoal", "slate", "silver", "ash"],
            "white": ["cream", "ivory", "off-white", "champagne", "pearl"],
            "pink": ["blush", "rose", "salmon", "coral", "peach", "magenta"],
        }

        color_keywords = [
            "burgundy",
            "maroon",
            "wine",
            "crimson",
            "scarlet",
            "ruby",
            "navy",
            "cobalt",
            "royal blue",
            "teal",
            "turquoise",
            "azure",
            "olive",
            "emerald",
            "sage",
            "mint",
            "hunter green",
            "tan",
            "beige",
            "camel",
            "khaki",
            "taupe",
            "champagne",
            "cream",
            "ivory",
            "charcoal",
            "slate",
            "coral",
            "peach",
            "salmon",
            "lavender",
            "lilac",
            "magenta",
            "rust",
            "copper",
            "gold",
            "silver",
            "bronze",
            "rose",
            "blush",
            "chocolate",
            "jet black",
            "midnight",
            "red",
            "blue",
            "green",
            "yellow",
            "black",
            "white",
            "gray",
            "grey",
            "brown",
            "pink",
            "purple",
            "orange",
            "denim",
        ]

        text_lower = text.lower()
        colors = []
        found_specific = set()

        for color in color_keywords:
            if color in text_lower and color not in colors:
                for generic, specifics in specific_shades.items():
                    if color in specifics:
                        found_specific.add(generic)
                colors.append(color)

        filtered_colors = []
        for color in colors:
            if color in specific_shades and color in found_specific:
                continue
            filtered_colors.append(color)

        return filtered_colors[:10]

    def _extract_tags_from_analysis(self, text: str) -> List[str]:
        """Extract key fashion tags from analysis text"""
        tag_keywords = [
            "dress",
            "shirt",
            "pants",
            "jacket",
            "skirt",
            "coat",
            "sweater",
            "sherwani",
            "kurta",
            "traditional",
            "ethnic",
            "casual",
            "formal",
            "elegant",
            "modern",
            "vintage",
            "classic",
            "oversized",
            "fitted",
            "loose",
            "tight",
            "flowy",
            "tailored",
            "structured",
            "cotton",
            "silk",
            "denim",
            "leather",
            "wool",
            "blend",
            "blended",
            "striped",
            "floral",
            "solid",
            "pattern",
            "print",
            "embroidered",
            "embellishments",
            "button",
            "zipper",
            "pocket",
            "sleeve",
            "collar",
            "pleated",
            "wedding",
            "festive",
            "cultural",
            "religious",
            "minimalistic",
        ]

        text_lower = text.lower()
        tags = []
        for tag in tag_keywords:
            if tag in text_lower and tag not in tags:
                tags.append(tag)

        return tags[:20]  # Return up to 20 tags

    def _get_fallback_analysis(self) -> FashionAnalysisResult:
        """Return fallback analysis when Azure Function fails"""
        return FashionAnalysisResult()

    def extract_fashion_metadata(
        self, analysis: FashionAnalysisResult, filename: str
    ) -> FashionMetadata:
        """Extract fashion metadata from analysis (already parsed)"""
        return FashionMetadata(
            item_type=analysis.item_type,
            category=analysis.category,
            style=analysis.style,
            season=analysis.season,
            occasion=analysis.occasion,
            material=analysis.material,
            brand=analysis.brand,
            fabric=analysis.fabric,
            pattern=analysis.pattern,
            primary_color=analysis.primary_color,
            shade=analysis.shade,
        )
