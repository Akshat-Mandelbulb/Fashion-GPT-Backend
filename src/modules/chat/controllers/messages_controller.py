import logging
from typing import List, Optional

from quart import Response, jsonify, request

from modules.chat.services import messages_service
from modules.images.models.image_model import FilePayload
from shared.utils.decorators import time_execution
from shared.utils.exceptions import ValidationError
from shared.utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)

ALLOWED_FILE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


class MessagesController:
    @classmethod
    def __validate_input(cls, form, files):
        if not form:
            raise ValidationError("Request body is missing or invalid.")

        query = form.get("query")
        uploaded_files = files.getlist("files")

        if not query or not query.strip():
            logger.warning("Missing or empty 'query' field in request body.")
            raise ValidationError("Message text is required and cannot be empty.")

        file_payloads: List[FilePayload] = []

        if uploaded_files:
            for file in uploaded_files:
                # Check file extension
                if file.filename:
                    file_ext = (
                        "." + file.filename.rsplit(".", 1)[-1].lower()
                        if "." in file.filename
                        else ""
                    )
                    if file_ext not in ALLOWED_FILE_EXTENSIONS:
                        raise ValidationError(
                            f"File '{file.filename}' has unsupported type. Allowed: {', '.join(ALLOWED_FILE_EXTENSIONS)}"
                        )
                content = file.read()
                file_payload = FilePayload(
                    filename=file.filename,
                    content=content,
                    content_type=file.content_type,
                )
                file_payloads.append(file_payload)

        return query, file_payloads

    @classmethod
    @time_execution
    async def add_conversation_message(cls, conversation_id: Optional[str] = None):
        """
        Adds a message to a conversation.

        Args:
            conversation_id (Optional[str]): The ID of the conversation. If None, a new conversation is created.

        Returns:
            Response: JSON response containing the added message data.
        """
        logger.info(
            f"Received request to add message. Conversation ID: {conversation_id}"
        )

        try:
            form = await request.form
            files = await request.files

            query, file_payloads = cls.__validate_input(form, files)

            generator = messages_service.add_conversation_message_through_streaming(
                text=query, conversation_id=conversation_id, files=file_payloads
            )
        except ValidationError:
            raise  # Re-raise validation errors
        except Exception as e:
            logger.error(f"Error processing message request: {str(e)}", exc_info=True)
            raise Exception(f"Failed to process message: {str(e)}")
        logger.info("Successfully added message to conversation.")

        return Response(generator, mimetype="text/event-stream")

    @staticmethod
    @time_execution
    async def get_conversation_messages(conversation_id: str):
        """
        Retrieves messages for a specific conversation.

        Args:
            conversation_id (str): The ID of the conversation.

        Returns:
            Response: JSON response containing the list of messages.
        """
        logger.info(
            f"Received request to get messages for conversation: {conversation_id}"
        )

        messages = await messages_service.get_conversation_messages(conversation_id)
        logger.info(f"Successfully retrieved {len(messages)} messages.")

        return jsonify(
            {
                "success": True,
                "data": [
                    to_camel_case_dict(message.model_dump()) for message in messages
                ],
            }
        )
