import ast
import asyncio
import logging
from typing import Dict, List, Optional

import httpx

from config import Config

# Note: Analysis model was moved to chat module
from modules.chat.models.analysis_model import FashionAnalysisResult

logger = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
RETRY_DELAY = 1  # seconds
BACKOFF_MULTIPLIER = 2

FASHION_ANALYSIS_PROMPT = """Act as a fashion analysis API.
Analyze the provided image and return a JSON object strictly following the schema below.
Analyse dress, fashion, style, fabric, pattern, color, shade, occasion, season, material, description, tags, additional colors, brand, detailed description.
Ignore background, environment, people, and other non-fashion elements.
CRITICAL INSTRUCTION: Your response must contain ONLY the JSON object. Do not include markdown code blocks (```json), do not include bold text, and do not include any conversational filler. Start your response with { and end it with }.

{
    "PRIMARY_COLOR": {hex: string, name: string}[],
    "SHADE": [],
    "FABRIC_MATERIAL": [],
    "PATTERN_PRINT": [],
    "CATEGORY": [],
    "ITEM_TYPE": [],
    "STYLE": [],
    "OCCASION": [],
    "SEASON": [],
    "MATERIALS": [],
    "DESCRIPTION": "",
    "TAGS": [],
    "ADDITIONAL_COLORS": {hex: string, name: string}[],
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
        logger.info("Initializing AzureVisionService [per-request instantation]")

    async def analyze_fashion_image(
        self, image_url: str, custom_prompt: Optional[str] = None
    ) -> FashionAnalysisResult:
        """
        Analyze fashion image using Azure Function with retry logic

        Args:
            image_url: SAS URL to the image in blob storage
            custom_prompt: Optional custom prompt override

        Returns:
            FashionAnalysisResult object with detailed analysis results
        """
        prompt = custom_prompt or FASHION_ANALYSIS_PROMPT

        for attempt in range(MAX_RETRIES):
            try:
                logger.info(
                    f"🚀 Calling Azure Function for image analysis (attempt {attempt + 1}/{MAX_RETRIES})..."
                )
                logger.info(f"   Image URL: {image_url}")

                # Make async HTTP POST request to Azure Function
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
                        logger.info(
                            f"✅ Azure Function analysis completed successfully"
                        )

                        # Extract the analysis text from Azure Function response
                        analysis_text = azure_result.get("analysis", "")
                        logger.info(
                            f"   Analysis text length: {len(analysis_text)} chars"
                        )

                        # Parse the analysis text into structured metadata
                        parsed_result = self._parse_azure_function_response(
                            analysis_text
                        )
                        logger.info(
                            f"   Parsed - Tags: {len(parsed_result.tags)}, Colors: {len(parsed_result.colors)}"
                        )

                        return parsed_result
                    elif response.status_code in [429, 500, 502, 503, 504]:
                        # Transient errors - retry
                        logger.warning(
                            f"⚠️ Azure Function returned transient error: {response.status_code}"
                        )
                        if attempt < MAX_RETRIES - 1:
                            delay = RETRY_DELAY * (BACKOFF_MULTIPLIER**attempt)
                            logger.info(f"   Retrying in {delay} seconds...")
                            await asyncio.sleep(delay)
                            continue
                        else:
                            logger.error(f"❌ Max retries exceeded for Azure Function")
                            return self._get_fallback_analysis()
                    else:
                        logger.error(
                            f"❌ Azure Function returned error status: {response.status_code}"
                        )
                        return self._get_fallback_analysis()

            except httpx.TimeoutException:
                logger.error(
                    f"❌ Azure Function request timeout (attempt {attempt + 1}/{MAX_RETRIES})"
                )
                if attempt < MAX_RETRIES - 1:
                    delay = RETRY_DELAY * (BACKOFF_MULTIPLIER**attempt)
                    await asyncio.sleep(delay)
                    continue
                else:
                    logger.error("❌ Max retries exceeded due to timeout")
                    return self._get_fallback_analysis()
            except Exception as e:
                logger.error(
                    f"❌ Error calling Azure Function (attempt {attempt + 1}/{MAX_RETRIES}): {str(e)}"
                )
                logger.error(f"   Image URL: {image_url}")
                if attempt < MAX_RETRIES - 1:
                    delay = RETRY_DELAY * (BACKOFF_MULTIPLIER**attempt)
                    await asyncio.sleep(delay)
                    continue
                else:
                    logger.exception("Full traceback:")
                    return self._get_fallback_analysis()

        # Fallback if all retries fail
        return self._get_fallback_analysis()

    def _parse_azure_function_response(
        self, analysis_text: str
    ) -> FashionAnalysisResult:
        """Parse Azure Function analysis text into structured metadata"""
        analysis_dict = ast.literal_eval(analysis_text)

        primary_color: List[Dict[str, str]] = analysis_dict.get("PRIMARY_COLOR", [])
        shade: List[str] = analysis_dict.get("SHADE", [])
        fabric: List[str] = analysis_dict.get("FABRIC_MATERIAL", [])
        pattern: List[str] = analysis_dict.get("PATTERN_PRINT", [])
        item_type = analysis_dict.get("ITEM_TYPE", [])
        category = analysis_dict.get("CATEGORY", [])
        colors = analysis_dict.get("ADDITIONAL_COLORS", [])
        style = analysis_dict.get("STYLE", [])
        season = analysis_dict.get("SEASON", [])
        occasion = analysis_dict.get("OCASSION", [])
        material = analysis_dict.get("MATERIALS", [])
        tags = analysis_dict.get("TAGS", [])
        brand = analysis_dict.get("BRAND", [])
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
