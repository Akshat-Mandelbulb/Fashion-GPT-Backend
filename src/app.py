from http.client import UNAUTHORIZED
from typing import Tuple

from quart import Blueprint, Quart, Response, jsonify
from quart_cors import cors

from config import Config
from database import close_db, init_db
from modules.auth.middelwares.auth_middleware import authenticate_request
from modules.auth.routes.auth_routes import auth_bp
from modules.chat.routes.conversations_routes import conversation_bp
from modules.collections.routes.collections_routes import collection_bp
from modules.images.routes.images_routes import images_bp
from modules.moodboard.routes.moodboard_routes import moodboard_bp
from shared.services.azure_email_service import AzureEmailService
from shared.services.azure_openai_service import AzureOpenAIService
from shared.utils.constants import IS_PRODUCTION, ErrorCodes
from shared.utils.exceptions import AppError
from shared.utils.logger_config import setup_logger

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

        # Initialize Azure services (they use singleton pattern)
        from shared.services.azure_openai_service import AzureOpenAIService
        from shared.services.azure_search_service import AzureSearchService
        from shared.services.azure_storage_service import AzureStorageService

        await AzureSearchService.create()
        await AzureStorageService.create()
        AzureOpenAIService()
        AzureEmailService()

    @app.after_serving
    async def shutdown():
        # Clean up Azure service connections (access via singleton)
        from shared.services.azure_search_service import AzureSearchService
        from shared.services.azure_storage_service import AzureStorageService

        try:
            openai_service = AzureOpenAIService._instance
            if openai_service:
                await openai_service.close()
                logger.info("Azure OpenAI Service closed.")
        except Exception as e:
            logger.error(f"Error closing Azure OpenAI Service: {e}")

        try:
            search_service = AzureSearchService._instance
            if search_service:
                await search_service.close()
                logger.info("Azure Search Service closed.")
        except Exception as e:
            logger.error(f"Error closing Azure Search Service: {e}")

        try:
            storage_service = AzureStorageService._instance
            if storage_service:
                await storage_service.close()
                logger.info("Azure Storage Service closed.")
        except Exception as e:
            logger.error(f"Error closing Azure Storage Service: {e}")

        # Clean up database connection
        await close_db()
        logger.info("Database connection closed.")

    # Load config
    app.config.from_object(Config)
    logger.info("Configuration loaded.")

    # Quart CORS setup (slightly different than Flask-CORS)
    cors(app)

    @app.before_request
    async def auth_middleware():
        await authenticate_request()

    # Register Blueprints
    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    # NOTE: Ensure your blueprints are also imported from 'quart' inside those files
    api_v1.register_blueprint(auth_bp)
    api_v1.register_blueprint(conversation_bp)
    api_v1.register_blueprint(images_bp)
    api_v1.register_blueprint(collection_bp)
    api_v1.register_blueprint(moodboard_bp)

    app.register_blueprint(api_v1)
    logger.info("Blueprints registered.")

    # --- Root Endpoint ---
    @app.route("/")
    async def root() -> Tuple[Response, int]:
        """Root endpoint for basic connectivity testing"""
        return (
            jsonify(
                {
                    "message": "Fashion GPT Backend API",
                    "version": "1.0.0",
                    "status": "running",
                    "endpoints": {"health": "/health", "api": "/api"},
                }
            ),
            200,
        )

    # --- Health Check Endpoint ---
    @app.route("/health")
    async def health_check() -> Tuple[Response, int]:
        """Health check endpoint for Azure App Service"""
        from datetime import datetime

        return (
            jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat()}),
            200,
        )

    # --- Error Handlers ---
    @app.errorhandler(AppError)
    async def handle_app_error(error: AppError):
        response = jsonify({"success": False, "error": error.to_dict()})
        response.status_code = error.status_code

        if error.status_code == UNAUTHORIZED:
            response.delete_cookie("accessToken")
            response.delete_cookie("refreshToken")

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
    app.run(port=Config.PORT, debug=not IS_PRODUCTION)
