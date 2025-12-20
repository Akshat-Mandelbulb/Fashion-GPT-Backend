import ast
import logging
from typing import List, Optional

import httpx

from config import Config
from models.analysis_model import FashionAnalysisResult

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
        analysis_dict = ast.literal_eval(analysis_text)

        primary_color: List[str] = analysis_dict.get("PRIMARY_COLOR", [])
        shade: List[str] = analysis_dict.get("SHADE", [])
        fabric: List[str] = analysis_dict.get("FABRIC_MATERIAL", [])
        pattern: List[str] = analysis_dict.get("PATTERN_PRINT", [])
        item_type = analysis_dict.get("ITEM_TYPE", "unknown")
        category = analysis_dict.get("CATEGORY", "unknown")
        colors = analysis_dict.get("ADDITIONAL_COLORS", [])
        style = analysis_dict.get("STYLE", "casual")
        season = analysis_dict.get("SEASON", "all-season")
        occasion = analysis_dict.get("OCASSION", "casual")
        material = analysis_dict.get("MATERIALS", "unknown")
        tags = analysis_dict.get("TAGS", [])
        brand = analysis_dict.get("BRAND", "unknown")
        description = analysis_dict.get("DESCRIPTION", "")
        detailed_description = analysis_dict.get("DETAILED_DESCRIPTION", "")

        return FashionAnalysisResult(
            description=description,
            detailed_description=detailed_description,
            tags=tags,
            colors=colors,
            item_type=item_type,
            category=category,
            style=style,
            season=season,
            occasion=occasion,
            material=material,
            brand=brand,
            fabric=fabric,
            pattern=pattern,
            primary_color=primary_color,
            shade=shade,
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

    def _get_fallback_analysis(self) -> FashionAnalysisResult:
        """Return fallback analysis when Azure Function fails"""
        return FashionAnalysisResult()
