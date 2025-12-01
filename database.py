from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
import logging
from flask import g

from config import settings

logger = logging.getLogger(__name__)

DATABASE_URL = settings.DATABASE_URL

if DATABASE_URL:
    connect_args = {}
    if DATABASE_URL.startswith("sqlite"):
        connect_args = {"check_same_thread": False}

    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=3600,
        connect_args=connect_args,
    )
    # Use scoped_session for Flask thread-safety
    SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))
    logger.info(f"Database engine created with URL: {DATABASE_URL}")
else:
    engine = None
    SessionLocal = None
    logger.warning("DATABASE_URL not set - database functionality will be unavailable")

Base = declarative_base()

def init_db():
    """Called on startup to create tables"""
    if engine:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")

def get_db():
    """
    Helper to get DB session from Flask global context (g).
    """
    if 'db' not in g:
        g.db = SessionLocal()
    return g.db

def close_db(e=None):
    """Closes the database session at the end of the request"""
    db = g.pop('db', None)
    if db is not None:
        db.close()