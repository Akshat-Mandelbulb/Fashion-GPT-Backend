import logging
from typing import Optional

from quart import jsonify, request

from config import Config
from models.message_model import MessageRole
from services import messages_service
from utils.decorators import time_execution
from utils.exceptions import ValidationError
from utils.helpers import to_camel_case_dict

logger = logging.getLogger(__name__)

# File upload constraints from Config
MAX_FILE_SIZE = Config.MAX_FILE_UPLOAD_SIZE
ALLOWED_FILE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_FILES_PER_REQUEST = Config.MAX_FILES_PER_REQUEST


class MessagesController:
    @staticmethod
    @time_execution
    async def add_conversation_message(conversation_id: Optional[str] = None):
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
            uploaded_files = files.getlist("files")

            if not form:
                raise ValidationError("Request body is missing or invalid.")

            query = form.get("query")

            if not query or not query.strip():
                logger.warning("Missing or empty 'query' field in request body.")
                raise ValidationError("Message text is required and cannot be empty.")

            # Validate uploaded files
            if uploaded_files:
                if len(uploaded_files) > MAX_FILES_PER_REQUEST:
                    raise ValidationError(
                        f"Too many files. Maximum {MAX_FILES_PER_REQUEST} files allowed per request."
                    )

                for file in uploaded_files:
                    # Check file size
                    file.seek(0, 2)  # Seek to end
                    file_size = file.tell()
                    file.seek(0)  # Reset to beginning

                    if file_size > MAX_FILE_SIZE:
                        raise ValidationError(
                            f"File '{file.filename}' exceeds maximum size of {MAX_FILE_SIZE / (1024*1024):.1f}MB"
                        )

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

            user_message, assistant_message, new_conversation = (
                await messages_service.add_conversation_message(
                    text=query, conversation_id=conversation_id, files=uploaded_files
                )
            )
        except ValidationError:
            raise  # Re-raise validation errors
        except Exception as e:
            logger.error(f"Error processing message request: {str(e)}", exc_info=True)
            raise Exception(f"Failed to process message: {str(e)}")
        logger.info("Successfully added message to conversation.")
        return jsonify(
            {
                "success": True,
                "data": to_camel_case_dict(
                    {
                        MessageRole.USER.value: user_message.model_to_dict(),
                        MessageRole.ASSISTANT.value: assistant_message.model_to_dict(),
                        "newConversation": (
                            new_conversation.model_to_dict()
                            if new_conversation
                            else None
                        ),
                    }
                ),
            }
        )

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
                    to_camel_case_dict(message.model_to_dict()) for message in messages
                ],
            }
        )
