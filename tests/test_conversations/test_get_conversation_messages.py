from typing import Any, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock

import pymongo
import pytest

from models.message_model import MessageRole
from services import messages_service
from tests.test_utils.test_utils_conversations import create_mock_conversation
from tests.test_utils.test_utils_messages import create_mock_message
from utils.constants import ErrorCodes, ErrorMessages
from utils.exceptions import ResourceNotFoundError

ENDPOINT = "/api/conversations/{}/messages"

def mock_db_setter(conversation_data: Optional[Dict[str, Any]], messages_data: List[Dict[str, Any]], monkeypatch):
    """
    Helper to mock the database connection and collections.
    """
    mock_db = MagicMock()

    # Mock conversations collection
    mock_conversations_collection = MagicMock()
    mock_conversations_collection.find_one = AsyncMock(return_value=conversation_data)

    # Mock messages collection
    mock_messages_collection = MagicMock()
    mock_cursor = MagicMock()
    mock_cursor.sort.return_value = mock_cursor
    mock_cursor.skip.return_value = mock_cursor
    mock_cursor.limit.return_value = mock_cursor

    # Mock async iteration
    mock_cursor.__aiter__.return_value = messages_data

    mock_messages_collection.find.return_value = mock_cursor
    mock_messages_collection.insert_many = AsyncMock()
    mock_messages_collection.count_documents = AsyncMock(return_value=len(messages_data))

    def get_collection_side_effect(name):
        if name == "conversations":
            return mock_conversations_collection
        if name == "messages":
            return mock_messages_collection
        return MagicMock()

    mock_db.get_collection.side_effect = get_collection_side_effect
    mock_db.__getitem__.side_effect = get_collection_side_effect

    # Mock get_db
    monkeypatch.setattr(messages_service, "get_db", MagicMock(return_value=mock_db))

    return mock_messages_collection, mock_cursor

async def test_get_conversation_messages_found(client, monkeypatch):
    """
    Test Case 1: Messages Found
    """
    conversation_id = "valid_conversation_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()
    mock_messages = [
        create_mock_message(conversation_id=conversation_id, query=f"Message {i}").model_to_dict(_id_check=False)
        for i in range(5)
    ]

    mock_db_setter(mock_conversation, mock_messages, monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 200
    json_data = await response.get_json()
    assert json_data["success"] is True
    assert len(json_data["data"]["results"]) == 5
    assert json_data["data"]["total"] == 5
    assert json_data["data"]["results"][0]["text"] == "Message 0"

async def test_get_conversation_messages_no_messages(client, monkeypatch):
    """
    Test Case 2: Conversation with No Messages
    """
    conversation_id = "valid_conversation_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()

    mock_db_setter(mock_conversation, [], monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 200
    json_data = await response.get_json()
    assert json_data["success"] is True
    assert json_data["data"]["results"] == []
    assert json_data["data"]["total"] == 0

async def test_get_conversation_messages_hardcoded_pagination_sort(client, monkeypatch):
    """
    Test Case 3: Hardcoded Pagination/Sort Check
    """
    conversation_id = "valid_conversation_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()

    mock_messages_collection, _ = mock_db_setter(mock_conversation, [], monkeypatch)

    await client.get(ENDPOINT.format(conversation_id))

    mock_messages_collection.find.assert_called_with(
        {"conversation_id": conversation_id},
        limit=20,
        skip=0,
        sort=[("created_at", pymongo.ASCENDING)]
    )

async def test_get_conversation_messages_fewer_than_limit(client, monkeypatch):
    """
    Test Case 4: Fewer than Limit
    """
    conversation_id = "valid_conversation_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()
    mock_messages = [
        create_mock_message(conversation_id, f"Message {i}").model_to_dict(_id_check=False)
        for i in range(15)
    ]

    mock_db_setter(mock_conversation, mock_messages, monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 200
    json_data = await response.get_json()
    assert len(json_data["data"]["results"]) == 15
    assert json_data["data"]["total"] == 15

async def test_get_conversation_messages_conversation_not_found(client, monkeypatch):
    """
    Test Case 5: Conversation Not Found
    """
    conversation_id = "non_existent_id"

    mock_db_setter(None, [], monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 404
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["code"] == ErrorCodes.RESOURCE_NOT_FOUND

async def test_get_conversation_messages_invalid_id_format(client, monkeypatch):
    """
    Test Case 6: Invalid ID Format
    """
    conversation_id = "malformed_id"

    # Mock DB to raise exception on find_one
    mock_db = MagicMock()
    mock_conversations_collection = MagicMock()
    mock_conversations_collection.find_one = AsyncMock(side_effect=Exception("Invalid ID format"))

    def get_collection_side_effect(name):
        if name == "conversations":
            return mock_conversations_collection
        return MagicMock()

    mock_db.get_collection.side_effect = get_collection_side_effect
    mock_db.__getitem__.side_effect = get_collection_side_effect

    monkeypatch.setattr(messages_service, "get_db", MagicMock(return_value=mock_db))

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert "Invalid ID format" in json_data["error"]["message"]
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

async def test_get_conversation_messages_db_connection_error(client, monkeypatch):
    """
    Test Case 7: Database Connection Error
    """
    conversation_id = "any_id"

    monkeypatch.setattr(messages_service, "get_db", MagicMock(return_value=None))

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

async def test_get_conversation_messages_data_transformation_error(client, monkeypatch):
    """
    Test Case 8: Data Transformation Error
    """
    conversation_id = "valid_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()
    # Malformed message document that causes transformation error
    mock_messages = [{"invalid_field": "data"}]

    mock_db_setter(mock_conversation, mock_messages, monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))
    print ("JSON: ", await response.get_json())
    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    # The exact error message depends on the model validation, but it should fail
    assert "error" in json_data
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

async def test_get_conversation_messages_general_exception(client, monkeypatch):
    """
    Test Case 9: General Service Exception
    """
    conversation_id = "any_id"

    # Mock DB to raise generic exception
    monkeypatch.setattr(messages_service, "get_db", MagicMock(side_effect=Exception("Unexpected error")))

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert "Unexpected error" in json_data["error"]["message"]
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

async def test_get_conversation_messages_response_structure(client, monkeypatch):
    """
    Test Case 10: Correct Response Structure
    """
    conversation_id = "valid_id"
    mock_conversation = create_mock_conversation(1, "Test Conversation").model_to_dict()
    mock_messages = [create_mock_message(conversation_id, query="Message").model_to_dict(_id_check=False)]

    mock_db_setter(mock_conversation, mock_messages, monkeypatch)

    response = await client.get(ENDPOINT.format(conversation_id))

    assert response.status_code == 200
    json_data = await response.get_json()
    assert "success" in json_data
    assert "data" in json_data
    assert isinstance(json_data["data"]["results"], list)
    assert len(json_data["data"]["results"]) > 0
    assert "text" in json_data["data"]["results"][0]
