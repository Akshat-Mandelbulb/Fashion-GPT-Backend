import logging

from quart import jsonify, request

from models.moodboard_model import MoodboardResponse
from services.moodboard_service import MoodboardService
from utils.exceptions import BadRequestError, ResourceNotFoundError

logger = logging.getLogger(__name__)

from utils.helpers import to_camel_case_dict


class MoodboardController:

    @staticmethod
    async def generate_moodboard():
        """
        Controller method to generate a moodboard.
        Expects JSON body with 'conversation_id' OR 'collection_id', and optional 'name'.
        """
        try:
            data = await request.get_json()
            if not data:
                raise BadRequestError("Request body is required")

            # Validate with Pydantic (optional but good practice)
            # request_model = MoodboardRequest(**data)

            conversation_id = data.get("conversationId")
            collection_id = data.get("collectionId")
            name = data.get("name", "Moodboard")

            if not conversation_id and not collection_id:
                raise BadRequestError(
                    "Either conversation_id or collection_id is required"
                )

            service = MoodboardService()
            moodboard, images_data = await service.generate_moodboard(
                conversation_id=conversation_id, collection_id=collection_id, name=name
            )

            return (
                jsonify(
                    {
                        "success": True,
                        "data": to_camel_case_dict(
                            MoodboardController._create_response(
                                moodboard, images_data
                            ).model_dump()
                        ),
                    }
                ),
                201,
            )

        except ValueError as e:
            raise BadRequestError(str(e))
        except ResourceNotFoundError as e:
            raise e  # Let global handler catch it
        except Exception as e:
            logger.error(
                f"Error in generate_moodboard controller: {str(e)}", exc_info=True
            )
            raise e

    @staticmethod
    async def get_moodboard(moodboard_id: str):
        service = MoodboardService()
        moodboard, images_data = await service.get_moodboard(moodboard_id)

        return (
            jsonify(
                {
                    "success": True,
                    "data": to_camel_case_dict(
                        MoodboardController._create_response(
                            moodboard, images_data
                        ).model_dump()
                    ),
                }
            ),
            200,
        )

    @staticmethod
    def _create_response(moodboard, images_data):
        # Create a map for fast lookup of image metadata
        image_map = {img.image_id: img for img in images_data}

        image_responses = []
        for mb_img in moodboard.images:
            img_meta = image_map.get(mb_img.image_id)
            if img_meta:
                # Start with full image data
                img_dict = img_meta.model_to_dict()
                # Add/Override with moodboard specific layout
                img_dict.update(
                    {
                        "position_x": mb_img.position_x,
                        "position_y": mb_img.position_y,
                        "width": mb_img.width,
                        "height": mb_img.height,
                        # Ensure annotaions are preserved if any
                        "annotations": mb_img.annotations,
                    }
                )
                image_responses.append(img_dict)
            else:
                # Fallback if image data missing
                image_responses.append(
                    {
                        "image_id": mb_img.image_id,
                        "position_x": mb_img.position_x,
                        "position_y": mb_img.position_y,
                        "width": mb_img.width,
                        "height": mb_img.height,
                    }
                )

        return MoodboardResponse(
            moodboard_id=moodboard.get_id(),
            name=moodboard.name,
            color_palette=moodboard.palette_json,
            style_summary=moodboard.style_summary_json,
            aesthetic_summary=moodboard.aesthetic_summary,
            layout=moodboard.layout_json,
            images=image_responses,
            total_images=len(moodboard.images),
            generated_at=moodboard.generated_at,
            conversation_id=moodboard.conversation_id,
            collection_id=moodboard.collection_id,
        )

    @staticmethod
    async def delete_moodboard(moodboard_id: str):
        service = MoodboardService()
        await service.delete_moodboard(moodboard_id)
        return (
            jsonify({"success": True, "message": "Moodboard deleted successfully"}),
            200,
        )
