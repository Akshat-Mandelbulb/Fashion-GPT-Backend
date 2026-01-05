import logging

from quart import Blueprint

from modules.images.controllers.images_controller import ImagesController

logger = logging.getLogger(__name__)

images_bp = Blueprint("images", __name__, url_prefix="/images")


@images_bp.get("/<string:imageId>")
async def get_image_by_id(imageId: str):
    """
    Route to get an image by its ID.

    Args:
        imageId: The ID of the image to retrieve.

    Returns:
        JSON response with the image details.
    """
    logger.info("📡 Endpoint hit: GET /images/image/{imageId}")
    return await ImagesController.get_image_by_id(imageId)
