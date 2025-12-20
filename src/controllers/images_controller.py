import logging

from quart import jsonify

from services.images_service import ImagesService
from utils.decorators import time_execution
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)


class ImagesController:
    """
    Controller to handle image-related HTTP requests.
    Delegates business logic to ImagesService.
    """

    @staticmethod
    @time_execution
    async def get_image_by_id(image_id: str):
        """
        Handle image upload request.

        Extracts file and designer ID from request, delegates processing to ImagesService,
        and returns the formatted response.
        """
        logger.info("📥 Received image upload request")

        image_service = ImagesService()
        response = await image_service.get_image_by_id(image_id)

        logger.info("📤 Sending successful response")
        return jsonify(
            {"success": True, "data": to_camel_case_dict(response.model_to_dict())}
        )
