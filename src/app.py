# app.py
from flask import Flask

from config import Config
from extensions import db, migrate


def create_app() -> Flask:
    app = Flask(__name__)

    # Load config from config.py
    app.config.from_object(Config)

    # Initialize plugins with the app
    db.init_app(app)
    migrate.init_app(app, db)

    @app.route("/")
    def init() -> str:
        return "Database is connected!"

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=Config.PORT, debug=True)
