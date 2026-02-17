import logging
from typing import Optional

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.asynchronous.mongo_client import AsyncMongoClient

from config import Config
from shared.utils.exceptions import DatabaseConnectionError

logger = logging.getLogger(__name__)

client: Optional[AsyncMongoClient] = None
db: Optional[AsyncDatabase] = None


def init_db() -> AsyncDatabase:
    """
    Initializes the MongoDB connection and sets the global db object.

    Returns:
        Database | None: The MongoDB database object if successful, None otherwise.
    """
    global client
    global db

    if client is None:
        try:
            # Connect to MongoDB using the URI with timeout configuration
            client = AsyncMongoClient(
                Config.MONGO_URI,
                serverSelectionTimeoutMS=5000,  # 5 second timeout for server selection
                connectTimeoutMS=10000,  # 10 second timeout for connection
                socketTimeoutMS=30000,  # 30 second timeout for socket operations
                maxPoolSize=50,  # Maximum connection pool size
                minPoolSize=10,  # Minimum connection pool size
                retryWrites=True,  # Retry write operations on transient failures
                retryReads=True,  # Retry read operations on transient failures
            )
            # Assign the specific database
            db = client.get_database(Config.MONGO_DB_NAME)
            logger.info("MongoDB connection successful.")
        except Exception as e:
            logger.error(f"Error connecting to MongoDB: {e}", exc_info=True)
            client = None
            db = None
            raise DatabaseConnectionError(f"Failed to connect to MongoDB: {e}")
    if db is None:
        raise DatabaseConnectionError("Failed to connect to MongoDB")
    return db


async def close_db(e=None):
    """
    Closes the MongoDB connection.

    Args:
        e (Exception, optional): An exception that occurred, if any.
    """
    global client
    global db

    # Close the client if it's open
    if isinstance(client, AsyncMongoClient):
        try:
            # 2. Call the client's close method
            await client.close()
        except Exception:
            # Ignore exceptions during close, as the main goal is to free the socket.
            pass

    # Clear both client and db references
    client = None
    db = None
    logger.info("MongoDB connection closed.")


async def get_db() -> AsyncDatabase:
    """
    Returns the current MongoDB database object.
    Checks if the connected client belongs to the current running loop.
    """
    global client, db
    if db is None:
        return init_db()

    return db
