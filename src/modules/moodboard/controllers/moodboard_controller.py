from quart import jsonify, request

from modules.moodboard.models.moodboard_model import MoodboardRequest
from modules.moodboard.services import moodboard_service
from shared.utils.exceptions import InvalidRequestError
from shared.utils.helpers import to_camel_case_dict


class MoodboardController:
    @staticmethod
    async def generate_moodboard():
        data = await request.get_json()

        if not data:
            raise InvalidRequestError("Request body is required")

        req = MoodboardRequest.model_validate(data)

        moodboard, images = await moodboard_service.generate_moodboard(req)

        response_data = {
            "moodboard": moodboard.to_response().model_dump(),
            "images": [image.to_response().model_dump() for image in images],
        }

        return jsonify({"success": True, "data": to_camel_case_dict(response_data)})

    @staticmethod
    async def get_moodboard_by_id(moodboard_id: str):
        moodboard = await moodboard_service.get_moodboard_by_id(moodboard_id)
        return jsonify(
            {
                "success": True,
                "data": to_camel_case_dict(moodboard.to_response().model_dump()),
            }
        )
