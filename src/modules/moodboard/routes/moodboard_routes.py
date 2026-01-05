import logging

from quart import Blueprint

from modules.moodboard.controllers.moodboard_controller import MoodboardController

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
async def get_moodboard_by_id(moodboard_id: str):
    """
    Generate a moodboard from a conversation or collection.
    """
    logger.info("📡 Endpoint hit: POST /moodboards/generate")
    return await MoodboardController.get_moodboard_by_id(moodboard_id)
