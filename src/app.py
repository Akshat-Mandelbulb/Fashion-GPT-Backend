from quart import Blueprint, Quart, jsonify
from quart_cors import cors

from config import Config
from database import close_db, init_db
from routes.collections_routes import collection_bp
from routes.conversations_routes import conversation_bp
from routes.images_routes import images_bp
from routes.moodboard_routes import moodboard_bp
from utils.constants import ErrorCodes
from utils.exceptions import AppError
from utils.logger_config import setup_logger

# Setup logger
logger = setup_logger()


def create_app() -> Quart:
    """
    Creates and configures the Quart application.
    """
    app = Quart(__name__)

    @app.before_serving
    async def startup():
        init_db()
        logger.info("Database initialized.")

    @app.after_serving
    async def shutdown():
        # Clean up connection
        close_db()
        logger.info("Database connection closed.")

    # Load config
    app.config.from_object(Config)
    logger.info("Configuration loaded.")

    # Quart CORS setup (slightly different than Flask-CORS)
    cors(app)

    # Register Blueprints
    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    # NOTE: Ensure your blueprints are also imported from 'quart' inside those files
    api_v1.register_blueprint(conversation_bp)
    api_v1.register_blueprint(images_bp)
    api_v1.register_blueprint(collection_bp)
    api_v1.register_blueprint(moodboard_bp)

    app.register_blueprint(api_v1)
    logger.info("Blueprints registered.")

    # --- Error Handlers ---
    @app.errorhandler(AppError)
    async def handle_app_error(error):
        response = jsonify({"success": False, "error": error.to_dict()})
        response.status_code = error.status_code
        return response

    @app.errorhandler(Exception)
    async def handle_generic_error(error):
        logger.error(f"Unhandled exception: {error}", exc_info=True)
        response = jsonify(
            {
                "success": False,
                "error": {
                    "code": ErrorCodes.INTERNAL_SERVER_ERROR,
                    "message": str(error) if error else "An unexpected error occurred.",
                },
            }
        )
        response.status_code = 500
        return response

    return app


# --- FIX FOR "APP NOT FOUND" ---
# Create the app instance globally so Uvicorn can find 'src.app:app'
app = create_app()

if __name__ == "__main__":
    # For debugging directly
    app.run(port=Config.PORT, debug=True)
