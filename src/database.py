from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

from config import Config

# Initialize
db = SQLAlchemy()


def configure_database(app: Flask):
    # 1. Load the URI from our Config logic
    uri = Config.get_db_uri()

    # 2. Inject into Flask App
    app.config["SQLALCHEMY_DATABASE_URI"] = uri
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = Config.SQLALCHEMY_TRACK_MODIFICATIONS

    # 3. Init App
    db.init_app(app)

    # 4. Create Tables
    with app.app_context():
        try:
            # Optional: Check connection
            if "sqlite" in uri:
                print("--> Connected to LOCAL SQLite")
            else:
                print("--> Connected to AZURE SQL")

            db.create_all()
            print("--> Tables verified/created.")
        except Exception as e:
            print(f"--> Database connection failed: {e}")
