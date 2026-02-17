from enum import Enum
from typing import Any, List, Literal, Optional, Sequence

from bson.typings import _DocumentType
from pymongo.asynchronous.collection import AsyncCollection, _WriteOp
from pymongo.results import BulkWriteResult, DeleteResult, UpdateResult
from pymongo.typings import _Pipeline

from database import get_db
from shared.utils.exceptions import DatabaseError


class MongoCollections(Enum):
    CONVERSATIONS = "conversations"
    MESSAGES = "messages"
    IMAGES = "images"
    COLLECTIONS = "collections"
    MOODBOARD = "moodboards"


class Mongo:
    @staticmethod
    async def get_collection(collection_name: MongoCollections) -> AsyncCollection:
        db = await get_db()
        collection = db.get_collection(collection_name.value)
        return collection

    @classmethod
    async def insert_one(
        cls, collection_name: MongoCollections, document: dict
    ) -> bool:
        try:
            collection = await cls.get_collection(collection_name)
            inserted_document = await collection.insert_one(document)
            if inserted_document.acknowledged:
                return True

            raise DatabaseError("Insertion not acknowledged")
        except Exception as e:
            raise e

    @classmethod
    async def insert_many(
        cls, collection_name: MongoCollections, documents: List[dict]
    ) -> bool:
        try:
            collection = await cls.get_collection(collection_name)
            inserted_document = await collection.insert_many(documents)
            if inserted_document.acknowledged:
                return True

            raise DatabaseError("Insertion not acknowledged")
        except Exception as e:
            raise e

    @classmethod
    async def find_one(
        cls, collection_name: MongoCollections, filters: dict, projection: dict = {}
    ) -> dict | None:
        try:
            collection = await cls.get_collection(collection_name)
            document = await collection.find_one(
                filter=filters, projection=cls.format_projection(projection)
            )
            return document
        except Exception as e:
            raise e

    @classmethod
    async def find(
        cls,
        collection_name: MongoCollections,
        filters: dict = {},
        projection: dict = {},
        sort: dict = {},
        skip: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[dict[Any, Any]] | None:
        try:
            collection = await cls.get_collection(collection_name)
            cursor = collection.find(
                filter=filters,
                projection=cls.format_projection(projection),
                skip=skip or 0,
                limit=limit or 0,
                sort=sort,
            )
            return await cursor.to_list()
        except Exception as e:
            raise e

    @classmethod
    async def update_one(
        cls,
        collection_name: MongoCollections,
        filters: dict = {},
        update: dict = {},
        upsert: bool = False,
    ) -> UpdateResult:
        try:
            collection = await cls.get_collection(collection_name)
            update_result = await collection.update_one(
                filter=filters, update=update, upsert=upsert
            )
            return update_result
        except Exception as e:
            raise e

    @classmethod
    async def update_many(
        cls,
        collection_name: MongoCollections,
        filters: dict = {},
        data: dict = {},
        upsert: bool = False,
    ) -> UpdateResult:
        try:
            collection = await cls.get_collection(collection_name)
            update_result = await collection.update_many(
                filter=filters, update=data, upsert=upsert
            )
            return update_result
        except Exception as e:
            raise e

    @classmethod
    async def bulk_write(
        cls,
        collection_name: MongoCollections,
        sequence: Sequence[_WriteOp[_DocumentType]],
    ) -> BulkWriteResult:
        try:
            collection = await cls.get_collection(collection_name)
            bulk_write_result = await collection.bulk_write(requests=sequence)
            return bulk_write_result
        except Exception as e:
            raise e

    @classmethod
    async def aggregate(
        cls, collection_name: MongoCollections, pipeline: _Pipeline
    ) -> List[dict]:
        try:
            collection = await cls.get_collection(collection_name)
            aggregate_result = await collection.aggregate(pipeline=pipeline)
            return await aggregate_result.to_list()
        except Exception as e:
            raise e

    @classmethod
    async def delete_one(
        cls, collection_name: MongoCollections, filters: dict = {}
    ) -> DeleteResult:
        try:
            collection = await cls.get_collection(collection_name)
            delete_result = await collection.delete_one(filter=filters)
            return delete_result
        except Exception as e:
            raise e

    @classmethod
    async def delete_many(
        cls, collection_name: MongoCollections, filters: dict = {}
    ) -> DeleteResult:
        try:
            collection = await cls.get_collection(collection_name)
            delete_result = await collection.delete_many(filter=filters)
            return delete_result
        except Exception as e:
            raise e

    @classmethod
    async def count_documents(
        cls, collection_name: MongoCollections, filters: dict = {}
    ) -> int:
        try:
            collection = await cls.get_collection(collection_name)
            count = await collection.count_documents(filter=filters)
            return count
        except Exception as e:
            raise e

    @staticmethod
    def format_projection(project: dict[str, Literal[0, 1]]) -> dict:
        project.setdefault("_id", 0)
        return project
