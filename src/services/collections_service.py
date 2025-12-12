import logging
from typing import List, Optional, Tuple

from database import get_db
from models.collections_model import Collection

logger = logging.getLogger(__name__)


async def create_collection(collection_name: str, user_id: str, collection_description: Optional[str]) -> Collection:
    db = get_db()

    collection_collection = db.get_collection("collections")

    new_collection = Collection(name=collection_name, description=collection_description, user_id=user_id)

    await collection_collection.insert_one(new_collection.model_to_dict())
    logger.info(f"Created new collection: {new_collection.get_id()}")

    return new_collection

async def get_collections(limit: int, offset: int) -> Tuple[List[Collection], int]:
    db = get_db()

    collection_collection = db.get_collection("collections")

    num_of_documents = await collection_collection.count_documents({})

    # If there are no documents
    if num_of_documents == 0:
        logger.info("No collections found")
        return [], 0

    if offset > num_of_documents:
        logger.warning(f"Offset {offset} is out of range. Total documents: {num_of_documents}")
        return [], 0

    cursor = collection_collection.find(skip=offset, limit=limit).sort("updated_at", -1)

    collection_list: List[Collection] = []

    # Convert cursor to list of Conversation objects
    async for document in cursor:
        conversation_instance = Collection.from_document(document)
        collection_list.append(conversation_instance)

    return collection_list, num_of_documents
