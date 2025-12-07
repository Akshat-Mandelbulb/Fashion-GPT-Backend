from flask import Blueprint, Flask
from flask_cors import CORS

from config import Config
from database import close_db, init_db
from routes.conversations_routes import conversation_bp
from routes.images_routes import images_bp
from utils.constants import ErrorCodes
from utils.logger_config import setup_logger

# Setup logger
logger = setup_logger()


def create_app() -> Flask:
    """
    Creates and configures the Flask application.

    Returns:
        Flask: The configured Flask application instance.
    """
    app = Flask(__name__)

    # Initialize the DB connection when the app starts
    init_db()
    logger.info("Database initialized.")

    app.teardown_appcontext(close_db)

    # Load config from config.py
    app.config.from_object(Config)
    logger.info("Configuration loaded.")

    CORS(app)

    api_v1 = Blueprint("api", __name__, url_prefix="/api")

    api_v1.register_blueprint(conversation_bp)
    api_v1.register_blueprint(images_bp)

    app.register_blueprint(api_v1)
    logger.info("Blueprints registered.")

    # Register error handlers
    from flask import jsonify

    from utils.exceptions import AppError

    @app.errorhandler(AppError)
    def handle_app_error(error):
        response = jsonify({"success": False, "error": error.to_dict()})
        response.status_code = error.status_code
        return response

    @app.errorhandler(Exception)
    def handle_generic_error(error):
        logger.error(f"Unhandled exception: {error}", exc_info=True)
        response = jsonify({
            "success": False,
            "error": {
                "code": ErrorCodes.INTERNAL_SERVER_ERROR,
                "message": str(error) if error else "An unexpected error occurred."
            }
        })
        response.status_code = 500
        return response

    return app


if __name__ == "__main__":
    app = create_app()
    logger.info(f"Starting application on port {Config.PORT}")
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
