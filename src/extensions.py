# extensions.py
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# Initialize the plugins, but don't bind them to the app yet.
db = SQLAlchemy()
migrate = Migrate()