import logging

import requests

from config import Config

# Note: Analysis model was moved to chat module
from modules.chat.models.analysis_model import FashionAnalysisResult
from shared.utils.decorators import time_execution

logger = logging.getLogger(__name__)


class AzureVisionService:
    @classmethod
    @time_execution
    async def analyze_fashion_image(cls, image_url: str) -> FashionAnalysisResult:
        """
        Analyze fashion image using Azure Function with retry logic

        Args:
            image_url: SAS URL to the image in blob storage
            custom_prompt: Optional custom prompt override

        Returns:
            FashionAnalysisResult object with detailed analysis results
        """
        try:
            logger.info(
                f"🚀 Calling Azure Function for image analysis - Image URL: {image_url}"
            )

            response = requests.post(
                Config.AZURE_FUNCTION_URL,
                json={"image_url": image_url},
                timeout=120.0,
            )

            if response.status_code == 200:
                azure_result = response.json()
                data = azure_result.get("data", "")
                return FashionAnalysisResult.model_validate(data)
            elif response.status_code in [429, 500, 502, 503, 504]:
                logger.warning(
                    f"⚠️ Azure Function returned transient error: {response.status_code}"
                )
                return cls._get_fallback_analysis()
            else:
                logger.error(
                    f"❌ Azure Function returned error status: {response.status_code}"
                )
                return cls._get_fallback_analysis()
        except Exception as e:
            logger.error(f"❌ Error calling Azure Function - Image URL: {image_url}")
            return cls._get_fallback_analysis()

    @staticmethod
    def _get_fallback_analysis() -> FashionAnalysisResult:
        """Return fallback analysis when Azure Function fails"""
        return FashionAnalysisResult()
