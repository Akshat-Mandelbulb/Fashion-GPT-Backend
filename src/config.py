import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY: str = os.environ.get('SECRET_KEY') or 'dev-key-please-change-in-prod'
    
    # SQLAlchemy
    SQLALCHEMY_DATABASE_URI: str = os.environ.get('DB_CONNECTION_STRING') or \
        'sqlite:///' + os.path.join(os.getcwd(), 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    
    # Application
    PORT: int = 8000