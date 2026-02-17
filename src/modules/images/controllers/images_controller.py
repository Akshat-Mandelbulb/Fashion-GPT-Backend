import logging

from quart import jsonify

from modules.images.services.images_service import ImagesService
from shared.utils.decorators import time_execution
from shared.utils.helpers import to_camel_case_dict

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
        Handle image retrieval request by ID.

        Args:
            image_id: The ID of the image to retrieve

        Returns:
            JSON response with image data or error
        """
        logger.info(f"📥 Received request to get image: {image_id}")

        if not image_id or not image_id.strip():
            from shared.utils.exceptions import ValidationError

            raise ValidationError("Image ID is required and cannot be empty")

        response = await ImagesService.get_image_by_id(image_id)

        logger.info(f"📤 Successfully retrieved image: {image_id}")
        return jsonify(
            {
                "success": True,
                "data": to_camel_case_dict(response.to_response().model_dump()),
            }
        )
