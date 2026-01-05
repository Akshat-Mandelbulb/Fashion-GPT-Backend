import logging

from quart import Blueprint

from modules.collections.controllers.collection_controller import CollectionsController

logger = logging.getLogger(__name__)

collection_bp = Blueprint("collections", __name__, url_prefix="/collections")


@collection_bp.post("")
async def create_collection():
    """
    Route to create a new collection.

    Returns:
        The created collection.
    """
    logger.info("📡 Endpoint hit: POST /collections")
    return await CollectionsController.create_collection()


@collection_bp.get("")
async def get_collections():
    logger.info("📡 Endpoint hit: GET /collections")
    return await CollectionsController.get_collections()


@collection_bp.get("/<string:collection_id>")
async def get_collection_by_id(collection_id: str):
    logger.info(f"📡 Endpoint hit: GET /collections/{collection_id}")
    return await CollectionsController.get_collection_by_id(collection_id)


@collection_bp.delete("/<string:collection_id>")
async def delete_collection(collection_id: str):
    """
    Route to delete a collection by ID.

    Args:
        collection_id: The ID of the collection to delete.

    Returns:
        The deleted collection.
    """
    logger.info(f"📡 Endpoint hit: DELETE /collections/{collection_id}")
    return await CollectionsController.delete_collection(collection_id)


@collection_bp.get("/<string:collection_id>/images")
async def get_collection_images(collection_id: str):
    logger.info(f"📡 Endpoint hit: GET /collections/{collection_id}/images")
    return await CollectionsController.get_collection_images(collection_id)


@collection_bp.post("/<string:collection_id>/images/<string:image_id>")
async def add_image_to_collection(collection_id: str, image_id: str):
    logger.info(
        f"📡 Endpoint hit: POST /collections/{collection_id}/images/images/{image_id}"
    )
    return await CollectionsController.add_image_to_collection(collection_id, image_id)


@collection_bp.delete("/<string:collection_id>/images/<string:image_id>")
async def remove_image_from_collection(collection_id: str, image_id: str):
    logger.info(
        f"📡 Endpoint hit: DELETE /collections/{collection_id}/images/images/{image_id}"
    )
    return await CollectionsController.remove_image_from_collection(
        collection_id, image_id
    )


@collection_bp.post("/manage-image")
async def manage_image_in_collections():
    logger.info("📡 Endpoint hit: POST /collections/manage-image")
    return await CollectionsController.manage_image_in_collections()


@collection_bp.get("/image/<string:image_id>")
async def get_image_collection_ids(image_id: str):
    logger.info(f"📡 Endpoint hit: GET /collections/image/{image_id}")
    return await CollectionsController.get_image_collection_ids(image_id)
