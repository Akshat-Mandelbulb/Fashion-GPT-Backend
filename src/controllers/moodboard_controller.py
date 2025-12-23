from quart import jsonify, request

from models.moodboard_model import MoodboardRequest
from services import moodboard_service
from utils.exceptions import InvalidRequestError
from utils.helpers import to_camel_case_dict


class MoodboardController:
    @staticmethod
    async def generate_moodboard():
        data = await request.get_json()

        if not data:
            raise InvalidRequestError("Request body is required")

        req = MoodboardRequest.model_validate(data)

        moodboard, images = await moodboard_service.generate_moodboard(req)

        response_data = {
            "moodboard": moodboard.model_to_dict(),
            "images": [image.model_to_dict() for image in images],
        }

        return jsonify({"success": True, "data": to_camel_case_dict(response_data)})

    @staticmethod
    async def get_moodboard_by_id(moodboard_id: str):
        moodboard = await moodboard_service.get_moodboard_by_id(moodboard_id)
        return jsonify(
            {"success": True, "data": to_camel_case_dict(moodboard.model_to_dict())}
        )
