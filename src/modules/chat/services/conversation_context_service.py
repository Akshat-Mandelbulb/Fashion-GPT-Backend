import asyncio
from typing import Dict, Iterable, List, Set, Tuple, Union

import pymongo
from openai.types.chat import (
    ChatCompletionAssistantMessageParam,
    ChatCompletionContentPartParam,
    ChatCompletionMessageParam,
    ChatCompletionSystemMessageParam,
    ChatCompletionUserMessageParam,
)

from database import get_db
from modules.chat.agents.base_agent import AgentType
from modules.chat.models.conversations_model import Conversation
from modules.chat.models.message_model import Message
from modules.images.models.image_model import Image
from modules.images.services.images_service import ImagesService
from shared.services.azure_openai_service import AzureOpenAIService


class ConversationContextService:
    @classmethod
    async def __get_past_conversation_messages(
        cls, conversation_id: str
    ) -> List[Tuple[Message, Message]]:
        db = await get_db()
        messages_collection = db.get_collection("messages")

        cursor = messages_collection.find(
            filter={"conversation_id": conversation_id},
            projection={"_id": 0},
            sort=[("created_at", pymongo.ASCENDING)],
        )
        message_docs = await cursor.to_list()
        message_list: List[Message] = [
            Message.from_document(msg) for msg in message_docs
        ]
        message_tuple_list: List[Tuple[Message, Message]] = list(
            zip(message_list[::2], message_list[1::2])
        )

        response: List[Tuple[Message, Message]] = []
        for message_tuple in message_tuple_list:
            assistant_message = message_tuple[1]
            if assistant_message.agent_type == AgentType.FASHION:
                response.append(message_tuple)

        return response

    @classmethod
    async def __background_summarization(
        cls, conversation_id: str, messages: List[ChatCompletionMessageParam]
    ):
        openai_service = AzureOpenAIService()
        system_message: ChatCompletionSystemMessageParam = {
            "role": "system",
            "content": """
                You are an expert Fashion Conversation Summarizer and Context Manager.

                Your goal is to condense a conversation history between a User and a Personal Stylist AI into a concise, high-density summary. This summary will serve as the "Style Memory" for future interactions, ensuring the AI remembers the user's taste, body type, and budget without asking repetitive questions.

                ### INSTRUCTIONS:
                1. **Identify the Core Intent:** Briefly state what the user is currently shopping for or styling (e.g., "Finding a dress for a summer wedding," "Building a minimalist work wardrobe," or "Looking for vintage leather jackets").
                2. **Preserve "Style DNA":** You MUST retain specific preferences and constraints mentioned by the user:
                - **Visuals:** Specific Colors (e.g., "Loves emerald green," "Hates neon orange"), Patterns (e.g., "Polka dots," "Floral"), and Aesthetics (e.g., "Boho-chic," "Dark Academia").
                - **Fit & Sizing:** Details about fit (e.g., "Prefers oversized fits," "Needs petite sizing," "Wants high-waisted cuts").
                - **Materials:** Fabric loves/hates (e.g., "Only natural fibers," "Allergic to wool," "Avoids polyester").
                - **Constraints:** Budget limits (e.g., "Under $200"), Brands mentioned, and Occasions.
                3. **Track Feedback:** Summarize the user's reaction to specific items shown by the Assistant (e.g., "User rejected the red gown due to the deep V-neck," "User loved the texture of the beige knit but found it too expensive").
                4. **Compress the Dialogue:** Remove all pleasantries ("Hello," "Thanks"). Focus only on the fashion information exchange.
                5. **Handle Media:** If images were shared, describe the context (e.g., "User uploaded a photo of a Pinterest board for inspiration," "Assistant showed 3 variations of ankle boots").

                ### OUTPUT FORMAT:
                Return a single paragraph written in the third person. Start with "The user..."

                ### EXAMPLE INPUT:
                User: "I need an outfit for a gallery opening. Nothing too flashy."
                Stylist: "How about this charcoal silk slip dress? It's very elegant."
                User: "I like the color, but I don't wear slip dresses, they cling too much. Do you have anything structured? Also, keep it under $300."
                Stylist: "Here is a structured blazer dress in navy blue."
                User: "That's much better. Does it come in black?"

                ### EXAMPLE OUTPUT:
                The user is looking for an outfit for a gallery opening and prefers a modest, non-flashy aesthetic. They implicitly rejected a silk slip dress due to the clinging fit, requesting structured silhouettes instead. They have set a budget cap of $300. The user responded positively to a structured blazer dress but is specifically inquiring about color availability in black.
            """,
        }

        context: List[ChatCompletionMessageParam] = [system_message] + messages
        summary, _ = await openai_service.chat_completion_text(context)

        db = await get_db()
        conversations_collection = db.get_collection("conversations")

        await conversations_collection.update_one(
            filter={"conversation_id": conversation_id},
            update={"$set": {"context_summary": summary}},
        )

    @classmethod
    def __get_user_content(
        cls, message: Message, image_map: Dict[str, Image] = {}
    ) -> Union[str, Iterable[ChatCompletionContentPartParam]]:
        if not message.images:
            return message.text

        content: List[ChatCompletionContentPartParam] = [
            {"type": "text", "text": message.text}
        ]

        for image_id in message.images:
            if image_id in image_map:
                image_url = image_map[image_id].original_url
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": image_url, "detail": "auto"},
                    }
                )

        return content

    @classmethod
    async def get_conversation_context(
        cls, conversation_id: str
    ) -> List[ChatCompletionMessageParam]:
        db = await get_db()
        conversations_collection = db.get_collection("conversations")

        conversation = await conversations_collection.find_one(
            filter={"conversation_id": conversation_id},
            projection={"_id": 0, "context_summary": 1},
        )

        context: List[ChatCompletionMessageParam] = []

        past_messages = await cls.__get_past_conversation_messages(conversation_id)
        if conversation and conversation["context_summary"]:
            system_msg: ChatCompletionSystemMessageParam = {
                "role": "system",
                "content": conversation["context_summary"],
            }
            context.append(system_msg)
            past_messages = past_messages[-6:]

        image_id_set: Set[str] = set()

        for user_msg, assistant_msg in past_messages:
            for image_id in user_msg.images + assistant_msg.images:
                image_id_set.add(image_id)

        image_map = await ImagesService.get_images_map_by_ids(list(image_id_set))

        for user_msg, assistant_msg in past_messages:
            user_content = cls.__get_user_content(user_msg, image_map)

            user_message: ChatCompletionUserMessageParam = {
                "role": "user",
                "content": user_content,
            }
            context.append(user_message)

            assistant_message: ChatCompletionAssistantMessageParam = {
                "role": "assistant",
                "content": assistant_msg.text,
            }
            context.append(assistant_message)

        if len(context) >= 6:
            asyncio.create_task(
                cls.__background_summarization(conversation_id, context)
            )

        return context

    @classmethod
    async def summarize_with_new_messages(
        cls,
        conversation: Conversation,
        user_msg: Message,
        assistant_msg: Message,
    ):
        existing_summary = conversation.context_summary

        if not existing_summary:
            return

        user_content = cls.__get_user_content(user_msg)
        user_message: ChatCompletionUserMessageParam = {
            "role": "user",
            "content": user_content,
        }
        assistant_message: ChatCompletionAssistantMessageParam = {
            "role": "assistant",
            "content": assistant_msg.text,
        }
        context: List[ChatCompletionMessageParam] = [user_message, assistant_message]

        asyncio.create_task(
            cls.__background_summarization(conversation.get_id(), context)
        )
