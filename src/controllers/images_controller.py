import logging

from quart import jsonify, request

from services.images_service import ImagesService
from utils.exceptions import InvalidRequestError
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)


class ImagesController:
    """
    Controller to handle image-related HTTP requests.
    Delegates business logic to ImagesService.
    """

    @staticmethod
    async def upload_conversation_images(conversation_id: str):
        """
        Handle image upload request.

        Extracts file and designer ID from request, delegates processing to ImagesService,
        and returns the formatted response.
        """
        logger.info("📥 Received image upload request")

        request_files = await request.files
        if "files" in request_files:
            files = request_files.getlist("files")
        else:
            logger.warning("❌ Request missing 'files' part")
            raise InvalidRequestError()
        form = await request.form
        designer_id = form.get("designerId", "Demo Designer")

        logger.info(f"   Designer ID: {designer_id}")

        image_service = ImagesService()
        response = await image_service.upload_conversation_images(
            conversation_id, files
        )

        logger.info("📤 Sending successful response")
        return jsonify(
            {"success": True, "data": to_camel_case_dict(response.model_to_dict())}
        )

    @staticmethod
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
