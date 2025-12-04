import logging
from typing import Dict, List, Optional, cast

import pymongo
from openai.types.chat import ChatCompletionMessageParam

from database import get_db
from models.conversations_model import Conversation
from models.message_model import Message, MessageRole
from orchestrator.master_orchestrator import MasterOrchestrator
from services import conversation_service

logger = logging.getLogger(__name__)


def add_conversation_message(text: str, conversationId: Optional[str] = None) -> Message:
    """
    Adds a message to a conversation and generates a response.

    Args:
        text (str): The user's message text.
        conversationId (Optional[str]): The ID of the conversation. If None, a new conversation is created.

    Returns:
        Message: The assistant's response message.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]

        # 1. Initialize conversation to None (or a sentinel value)
        conversation = None
        isNewCollection = False

        if conversationId is not None:
            # 2. Attempt to find the existing conversation
            conversation_dict = conversation_collection.find_one(filter={"_id": conversationId})

            if conversation_dict is not None:
                # 3. If found, load it
                conversation = Conversation.from_document(conversation_dict)

        # 4. If conversation is still None (either conversationId was None, or lookup failed)
        if conversation is None:
            # 5. Create a new conversation
            logger.info("Creating new conversation for message.")
            conversation = conversation_service.create_conversation()
            conversationId = conversation._id
            isNewCollection = True

        orchestrator = MasterOrchestrator(conversationId)

        new_message = Message(
            conversationId=conversationId, role=MessageRole.USER.value, text=text
        )

        previous_messages = []

        if not isNewCollection:
            previous_messages = get_conversation_messages(conversationId or "")

        conversation_history: List[ChatCompletionMessageParam] = [
            cast(ChatCompletionMessageParam, {"role": message.role, "content": message.text})
            for message in previous_messages[-10:]
        ]

        logger.info(f"Processing query for conversation: {conversationId}")
        response = orchestrator.process_query(text, conversation_history)

        response_message = Message(conversationId=conversationId, role=MessageRole.ASSISTANT.value, text=response["answer"])

        messages_collection = db["messages"]
        messages_collection.insert_many(message.toDict(_idCheck=False) for message in [new_message, response_message])
        logger.info("Messages saved to database.")

        return response_message
    except Exception as e:
        logger.error(f"Error in add_conversation_message: {str(e)}", exc_info=True)
        raise e


def get_conversation_messages(conversationId: str):
    """
    Retrieves messages for a specific conversation.

    Args:
        conversationId (str): The ID of the conversation.

    Returns:
        List[Message]: A list of message objects.
    """
    db = get_db()
    try:
        if db is None:
            logger.error("Database connection is not available.")
            raise Exception("Database connection is not available.")

        conversation_collection = db["conversations"]

        conversation = conversation_collection.find_one(filter={"_id": conversationId})

        if conversation is None:
            logger.warning(f"Conversation not found: {conversationId}")
            raise Exception("Conversation not found")

        messages_collection = db["messages"]

        cursor = messages_collection.find(
            {"conversationId": conversationId},
            limit=30,
            skip=0,
            sort=[("createdAt", pymongo.ASCENDING)],
        )

        message_list: List[Message] = []

        for document in cursor:
            message = Message.from_document(document)
            message_list.append(message)

        return message_list
    except Exception as e:
        logger.error(f"Error in get_conversation_messages: {str(e)}", exc_info=True)
        raise e
