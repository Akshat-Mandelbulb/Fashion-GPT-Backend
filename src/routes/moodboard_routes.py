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
