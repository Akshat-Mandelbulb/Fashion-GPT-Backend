from typing import List
from unittest.mock import AsyncMock, patch

import pytest
from quart import jsonify, request

import services.conversation_service as conversation_service
from models.conversations_model import Conversation
from tests.test_utils.test_utils_conversations import create_mock_conversation
from utils.constants import ErrorCodes, ErrorMessages
from utils.helpers import to_camel_case_dict

ENDPOINT = "/api/conversations"
DEFAULT_OFFSET = 0
DEFAULT_LIMIT = 20


def mock_service_setter(total: int, conversations: List[Conversation], monkeypatch):
    """Set the mock service method"""

    mock_total = total
    mock_conversations = conversations
    mock_service_method = AsyncMock(return_value=(mock_conversations, mock_total))
    monkeypatch.setattr(conversation_service, "get_conversations", mock_service_method)

    return mock_service_method


async def test_get_conversations_no_query_parameter(client, monkeypatch):
    """
    Test: User hits the endpoint with no query parameters.
    Params: limit=20, offset=0 (from defaults)
    Response: Returns the first 20 conversations and a 200 OK status.
    """

    mock_list = [
        create_mock_conversation(i, "Conversation " + str(i))
        for i in range(DEFAULT_LIMIT + 10)
    ]

    mock_service_method = mock_service_setter(
        len(mock_list), mock_list[:DEFAULT_LIMIT], monkeypatch
    )

    response = await client.get(ENDPOINT)
    assert response.status_code == 200

    json = await response.get_json()
    data = json["data"]

    assert data["limit"] == DEFAULT_LIMIT
    assert data["offset"] == DEFAULT_OFFSET
    assert data["total"] == len(mock_list)
    assert data["size"] == DEFAULT_LIMIT
    assert data["results"] == [to_camel_case_dict(conv.model_to_dict()) for conv in mock_list[:DEFAULT_LIMIT]]

    mock_service_method.assert_called_once_with(DEFAULT_LIMIT, DEFAULT_OFFSET)


async def test_get_conversations_specific_page(client, monkeypatch):
    """
    Test: User requests a specific page
    Params: limit=10, offset=30
    Response: Returns 10 conversations starting from the 31st and a 200 OK status.
    """

    OFFSET = 30
    LIMIT = 10

    mock_list = [
        create_mock_conversation(i, "Conversation " + str(i))
        for i in range(OFFSET + LIMIT)
    ]

    mock_service_setter(len(mock_list), mock_list, monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": LIMIT, "offset": OFFSET})
    assert response.status_code == 200
    json = await response.get_json()
    data = json["data"]
    assert data["limit"] == LIMIT
    assert data["offset"] == OFFSET
    assert data["total"] == len(mock_list)
    assert data["results"] == [to_camel_case_dict(conv.model_to_dict()) for conv in mock_list]


async def test_get_conversations_offset_beyond_total(client, monkeypatch):
    """
    Test: The database has conversations (total=100), but offset (100) is beyond the total count, resulting in an empty list.
    Params: limit=10, offset=100
    Response: Returns an empty results list (size=0), the correct total count, and a 200 OK status.
    """

    mock_total = 100
    mock_service_method = mock_service_setter(mock_total, [], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": 10, "offset": 100})

    mock_service_method.assert_called_once_with(10, 100)

    # 2. Check the HTTP status code
    assert response.status_code == 200

    # 3. Check the JSON response content
    json_data = await response.get_json()
    assert json_data["success"] is True

    # Check that the data reflects the query parameters and the service results
    assert json_data["data"]["limit"] == 10
    assert json_data["data"]["offset"] == 100
    assert (
        json_data["data"]["total"] == mock_total
    )  # Should report the true total count
    assert json_data["data"]["size"] == 0  # The size of the returned list is 0
    assert json_data["data"]["results"] == []  # The results array is empty


async def test_get_conversations_offset_exceeds_total(client, monkeypatch):
    """
    Test: The last page has fewer conversations than the limit.
    Params: limit=20, offset=80 (where total is 90)
    Response: Returns 10 conversations and a 200 OK status.
    """

    LIMIT = 20
    OFFSET = 80
    TOTAL = 90

    mock_list = [
        create_mock_conversation(i, "Conversation " + str(i)) for i in range(TOTAL)
    ]

    size = OFFSET + LIMIT - TOTAL if OFFSET + LIMIT > TOTAL else LIMIT
    start = OFFSET
    end = OFFSET + size

    mock_service_method = mock_service_setter(TOTAL, mock_list[start:end], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": LIMIT, "offset": OFFSET})

    mock_service_method.assert_called_once_with(LIMIT, OFFSET)

    assert response.status_code == 200

    json = await response.get_json()
    assert json["success"] is True

    data = json["data"]

    assert data["limit"] == LIMIT
    assert data["offset"] == OFFSET
    assert data["total"] == TOTAL
    assert data["size"] == size
    assert data["results"] == [to_camel_case_dict(conv.model_to_dict()) for conv in mock_list[start:end]]


async def test_get_conversations_total_empty_database(client, monkeypatch):
    """
    Test: The database is empty.
    Params: limit=20, offset=0
    Response:Returns an empty results list (size=0), total=0, and a 200 OK status.
    """

    mock_service_setter(0, [], monkeypatch)

    response = await client.get(ENDPOINT)
    assert response.status_code == 200
    json = await response.get_json()
    data = json["data"]
    assert data["limit"] == DEFAULT_LIMIT
    assert data["offset"] == DEFAULT_OFFSET
    assert data["total"] == 0
    assert data["size"] == 0
    assert data["results"] == []


async def test_get_conversations_negative_limit(client, monkeypatch):
    """
    Test: The user provides a negative value for limit.
    Params: limit=-5, offset=0
    Response: Returns a 400 Bad Request with an error message.
    """

    mock_service_setter(0, [], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": -10})
    assert response.status_code == 400
    json = await response.get_json()
    assert json["error"]["message"] == ErrorMessages.VALIDATION_FAILED
    assert json["error"]["code"] == ErrorCodes.VALIDATION_FAILED


async def test_get_conversations_0_limit(client, monkeypatch):
    """
    Test: The user provides a limit of 0.
    Params: limit=0, offset=0
    Response: Returns a 400 Bad Request with an error message.
    """

    mock_service_setter(0, [], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": 0})
    assert response.status_code == 400
    json = await response.get_json()
    assert json["error"]["message"] == ErrorMessages.VALIDATION_FAILED
    assert json["error"]["code"] == ErrorCodes.VALIDATION_FAILED


async def test_get_conversations_negative_offset(client, monkeypatch):
    """
    Test: The user provides a negative value for offset.
    Params: limit=20, offset=-10
    Response: Returns a 400 Bad Request with an error message.
    """

    mock_service_setter(0, [], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"offset": -10})
    assert response.status_code == 400
    json = await response.get_json()
    assert json["error"]["message"] == ErrorMessages.VALIDATION_FAILED
    assert json["error"]["code"] == ErrorCodes.VALIDATION_FAILED


async def test_get_conversations_limit_exceeds_max(client, monkeypatch):
    """
    Test: The user provides a limit greater than MAX_LIMIT (50).
    Params: limit=51, offset=0
    Response: Returns a 400 Bad Request with a specific message about the maximum limit.
    """

    mock_service_setter(0, [], monkeypatch)

    response = await client.get(ENDPOINT, query_string={"limit": 51})
    assert response.status_code == 400
    json = await response.get_json()
    assert (
        json["error"]["message"]
        == ErrorMessages.LIMIT_EXCEEDED.format(limit=51, max_limit=50)
    )
    assert json["error"]["code"] == ErrorCodes.VALIDATION_FAILED
