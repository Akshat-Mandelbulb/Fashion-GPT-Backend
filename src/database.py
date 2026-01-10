import asyncio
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

    # 1. Get the current loop running this specific request
    try:
        current_loop = asyncio.get_running_loop()
    except RuntimeError:
        current_loop = None

    # 2. Check if we have a client
    if client is not None:
        try:
            client_loop = getattr(client, "io_loop", None)
            if client_loop and client_loop.is_closed():
                logger.warning("⚠️ MongoDB client loop is closed. Reconnecting...")
                await close_db()
            elif client_loop != current_loop:
                # Log a warning but DO NOT close. Closing causes 'Cannot use AsyncMongoClient after close'
                # if other parts of the request are using the db instance.
                # If they are truly incompatible, we will get a RuntimeError about Futures attached to different loops.
                logger.debug(
                    "⚠️ Loop mismatch detected (Main Loop vs Request Loop) but loop is open. "
                    "Keeping connection to avoid interrupting concurrent operations."
                )
        except Exception as e:
            logger.error(f"Error checking DB loop status: {e}")
            # If we can't verify, safer to leave it unless it's known broken

    # 3. Re-initialize if necessary
    if db is None:
        return init_db()

    return db
