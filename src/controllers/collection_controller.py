import logging

from quart import jsonify, request

from models.collections_model import CreateCollectionRequest
from services import collections_service
from utils.exceptions import InvalidRequestError
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)

class CollectionsController:
    @staticmethod
    async def create_collection():
        logger.info("Received request to get conversations.")

        raw_data = await request.get_json() or {}

        if not raw_data:
            raise InvalidRequestError()

        validated_data = CreateCollectionRequest(**raw_data)




        new_collection = await collections_service.create_collection(collection_name=validated_data.name,
        user_id=validated_data.userId,collection_description=validated_data.description, )

        return jsonify({"success": True, "data": to_camel_case_dict(new_collection.model_to_dict())}), 201
