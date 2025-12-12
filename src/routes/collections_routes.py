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
