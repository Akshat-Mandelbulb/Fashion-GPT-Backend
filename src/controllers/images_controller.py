import logging

from flask import jsonify, request

from services.images_service import ImagesService
from utils.constants import ErrorMessages
from utils.exceptions import InvalidRequestError, ResourceNotFoundError
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)

class ImagesController:
    """
    Controller to handle image-related HTTP requests.
    Delegates business logic to ImagesService.
    """

    @staticmethod
    async def upload_images():
        """
        Handle image upload request.

        Extracts file and designer ID from request, delegates processing to ImagesService,
        and returns the formatted response.
        """
        logger.info("📥 Received image upload request")

        if "file" not in request.files:
            logger.warning("❌ Request missing 'file' part")
            raise ResourceNotFoundError()

        file = request.files['file']
        designer_id = request.form.get("designerId", "Demo Designer")

        logger.info(f"   Designer ID: {designer_id}")

        image_service = ImagesService()
        response = await image_service.process_image_upload(file, designer_id)

        logger.info("📤 Sending successful response")
        return jsonify({"success": True, "data": to_camel_case_dict(response.model_to_dict())})

    @staticmethod
    async def bulk_upload_images():
        files = request.files.getlist("files")
        designer_id = request.form.get("designer_id", "Demo Designer")

        logger.info(f"📥 Received bulk image upload request. Files count: {len(files)}")

        if not files:
            logger.warning("❌ No files provided in bulk upload request")
            raise InvalidRequestError(message=ErrorMessages.NO_SELECTED_FILE)

        image_service = ImagesService()
        response = await image_service.process_bulk_image_upload(designer_id, files)

        logger.info("📤 Sending bulk upload response")
        return jsonify({"success": True, "data": to_camel_case_dict(response.model_to_dict())})

    @staticmethod
    async def upload_conversation_images(conversationId: str):
        """
        Handle image upload request.

        Extracts file and designer ID from request, delegates processing to ImagesService,
        and returns the formatted response.
        """
        logger.info("📥 Received image upload request")

        if "files" in request.files:
            files = request.files.getlist("files")
        else:
            logger.warning("❌ Request missing 'files' part")
            raise InvalidRequestError()
        designer_id = request.form.get("designerId", "Demo Designer")

        logger.info(f"   Designer ID: {designer_id}")

        image_service = ImagesService()
        response = await image_service.upload_conversation_images(conversation_id=conversationId, files=files )

        logger.info("📤 Sending successful response")
        return jsonify({"success": True, "data": to_camel_case_dict(response.model_to_dict())})
