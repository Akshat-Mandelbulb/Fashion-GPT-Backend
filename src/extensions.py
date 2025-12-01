# extensions.py
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

# Initialize the plugins, but don't bind them to the app yet.
db = SQLAlchemy()
migrate = Migrate()
