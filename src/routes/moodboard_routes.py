import logging

from quart import Blueprint

from controllers.moodboard_controller import MoodboardController

logger = logging.getLogger(__name__)

moodboard_bp = Blueprint("moodboards", __name__, url_prefix="/moodboards")


@moodboard_bp.post("/generate")
async def generate_moodboard():
    """
    Generate a moodboard from a conversation or collection.
    """
    logger.info("📡 Endpoint hit: POST /moodboards/generate")
    return await MoodboardController.generate_moodboard()


@moodboard_bp.get("/<string:moodboard_id>")
async def get_moodboard(moodboard_id: str):
    """
    Get a moodboard by ID.
    """
    logger.info(f"📡 Endpoint hit: GET /moodboards/{moodboard_id}")
    return await MoodboardController.get_moodboard(moodboard_id)


@moodboard_bp.delete("/<string:moodboard_id>")
async def delete_moodboard(moodboard_id: str):
    """
    Delete a moodboard by ID.
    """
    logger.info(f"📡 Endpoint hit: DELETE /moodboards/{moodboard_id}")
    return await MoodboardController.delete_moodboard(moodboard_id)
