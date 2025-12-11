import logging

from quart import Blueprint

from controllers.images_controller import ImagesController

logger = logging.getLogger(__name__)

images_bp = Blueprint("images", __name__, url_prefix="/images")

@images_bp.post("/upload")
async def upload_images():
    """
    Route to upload images.

    Expects a multipart/form-data request with:
    - file: The image file to upload.
    - designerId: (Optional) The ID of the designer.

    Returns:
        JSON response with upload details and analysis results.
    """
    logger.info("📡 Endpoint hit: POST /images/upload")
    return await ImagesController.upload_images()

@images_bp.post("/bulk-upload")
async def bulk_upload_images():
    """
    Route to bulk upload images.

    Expects a multipart/form-data request with:
    - files: List of image files to upload.
    - designerId: (Optional) The ID of the designer.

    Returns:
        JSON response with upload details and analysis results.
    """
    logger.info("📡 Endpoint hit: POST /images/bulk-upload")
    return await ImagesController.bulk_upload_images()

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
