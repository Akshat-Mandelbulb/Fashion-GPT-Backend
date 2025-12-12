import logging

from quart import Blueprint

from controllers.collection_controller import CollectionsController

logger = logging.getLogger(__name__)

collection_bp = Blueprint("collections", __name__, url_prefix="/collections")

@collection_bp.post("")
async def create_collection():
    """
    Route to create a new conversation.

    Returns:
        The created conversation.
    """
    logger.info("📡 Endpoint hit: POST /collections")
    return await CollectionsController.create_collection()

@collection_bp.get("")
async def get_collections():
    logger.info("📡 Endpoint hit: GET /collections")
    return await CollectionsController.get_collections()

@collection_bp.get("/<string:collection_id>")
async def get_conversation_by_id(collection_id: str):
    logger.info(f"📡 Endpoint hit: GET /collections/{collection_id}")
    return await CollectionsController.get_collection_by_id(collection_id)
