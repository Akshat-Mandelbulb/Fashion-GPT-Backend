import asyncio
import logging
from typing import List, Optional, Tuple

from database import get_db
from models.collections_model import Collection
from models.image_model import Image
from utils.constants import ErrorMessages
from utils.exceptions import ResourceNotFoundError

logger = logging.getLogger(__name__)


async def create_collection(
    collection_name: str, user_id: str, collection_description: Optional[str]
) -> Collection:
    db = get_db()

    collection_collection = db.get_collection("collections")

    new_collection = Collection(
        name=collection_name, description=collection_description, user_id=user_id
    )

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
        logger.warning(
            f"Offset {offset} is out of range. Total documents: {num_of_documents}"
        )
        return [], 0

    cursor = collection_collection.find(skip=offset, limit=limit).sort("updated_at", -1)

    collection_list: List[Collection] = []

    async for document in cursor:
        collection_instance = Collection.from_document(document)
        collection_list.append(collection_instance)

    return collection_list, num_of_documents


async def get_collection_by_id(collection_id: str) -> Collection:
    """
    Retrieves a specific collection by its ID.

    Args:
        collection_id (str): The ID of the collection.

    Returns:
        Collection: The collection object.
    """
    db = get_db()
    collection_collection = db.get_collection("collections")

    document = await collection_collection.find_one({"collection_id": collection_id})

    if document:
        return Collection.from_document(document)

    logger.warning(f"Collection not found: {collection_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=collection_id)
    )


async def delete_collection(collection_id: str) -> bool:
    """
    Deletes a collection by its ID.

    Args:
        collection_id (str): The ID of the collection to delete.

    Returns:
        bool: True if the collection was deleted, False otherwise.
    """
    db = get_db()

    # Check if collection exists first (optional, but good for specific error)
    # Or rely on delete_one result.

    collections_images_collection = db.get_collection("collections_images")
    collection_collection = db.get_collection("collections")

    # Execute deletions in parallel
    _, result = await asyncio.gather(
        collections_images_collection.delete_many({"collection_id": collection_id}),
        collection_collection.delete_one({"collection_id": collection_id}),
    )

    if result.deleted_count > 0:
        logger.info(f"Deleted collection: {collection_id}")
        return True

    logger.warning(f"collection not found for deletion: {collection_id}")
    raise ResourceNotFoundError(
        ErrorMessages.RESOURCE_NOT_FOUND.format(id=collection_id)
    )


async def get_collection_images(
    collection_id: str, limit: int, offset: int
) -> Tuple[List[Image], int]:
    db = get_db()
    collections_collection = db.get_collection("collections")
    images_collection = db.get_collection("images")  # Direct access for batch query

    document = await collections_collection.find_one({"collection_id": collection_id})

    if not document:
        raise ResourceNotFoundError()

    all_image_ids = document.get("images", [])
    total_count = len(all_image_ids)

    if total_count == 0:
        logger.info("No images found in this collection")
        return [], 0

    target_ids = all_image_ids[offset : offset + limit]

    if not target_ids:
        return [], total_count

    cursor = images_collection.find({"image_id": {"$in": target_ids}})

    image_docs = await cursor.to_list(length=None)
    docs_map = {doc["image_id"]: Image.from_document(doc) for doc in image_docs}
    images = [docs_map[img_id] for img_id in target_ids if img_id in docs_map]

    return images, total_count


async def add_image_to_collection(collection_id: str, image_id: str):
    db = get_db()

    images_collection = db.get_collection("images")
    collections_collection = db.get_collection("collections")

    await asyncio.gather(
        images_collection.update_one(
            filter={"image_id": image_id},
            update={"$push": {"collection_ids": collection_id}},
        ),
        collections_collection.update_one(
            filter={"collection_id": collection_id},
            update={"$push": {"images": image_id}},
        ),
    )


async def remove_image_from_collection(collection_id: str, image_id: str):
    db = get_db()

    images_collection = db.get_collection("images")
    collections_collection = db.get_collection("collections")

    await asyncio.gather(
        images_collection.update_one(
            filter={"image_id": image_id},
            update={"$pull": {"collection_ids": collection_id}},
        ),
        collections_collection.update_one(
            filter={"collection_id": collection_id},
            update={"$pull": {"images": image_id}},
        ),
    )
