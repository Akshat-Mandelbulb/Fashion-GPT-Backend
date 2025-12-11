from unittest.mock import AsyncMock

import pytest

import services.conversation_service as conversation_service
from tests.test_utils.test_utils_conversations import (
    ID_PREFIX, create_mock_conversation)
from utils.constants import ErrorCodes, ErrorMessages
from utils.exceptions import (DatabaseConnectionError, ResourceNotFoundError,
                              ValidationError)
from utils.helpers import to_camel_case_dict

ENDPOINT = "/api/conversations"


def mock_service_setter(return_value, side_effect, monkeypatch):
    """Set the mock service method"""
    mock_service_method = AsyncMock(return_value=return_value, side_effect=side_effect)
    monkeypatch.setattr(
        conversation_service, "get_conversation_by_id", mock_service_method
    )
    return mock_service_method


async def test_get_conversation_found(client, monkeypatch):
    """
    Test Case 1: Conversation Found
    Description: The request provides a valid, existing conversation ID.
    Expected Outcome: Returns the specific conversation's data with success: True and a 200 OK status.
    """
    mock_conversation = create_mock_conversation(1, "Test Conversation")

    mock_service_setter(mock_conversation, None, monkeypatch)

    response = await client.get(f"{ENDPOINT}/{mock_conversation._id}")

    assert response.status_code == 200
    json_data = await response.get_json()
    assert json_data["success"] is True
    assert json_data["data"] == to_camel_case_dict(mock_conversation.model_to_dict())


async def test_get_conversation_not_found(client, monkeypatch):
    """
    Test Case 2: Conversation Not Found
    Description: The request provides a validly formatted ID that does not exist in the database.
    Expected Outcome: Returns a 400 Bad Request with success: False and the message "Conversation not found".
    """
    error_message = "Conversation not found"

    mock_service_setter(None, ResourceNotFoundError(error_message), monkeypatch)

    response = await client.get(f"{ENDPOINT}/{ID_PREFIX}non_existent_id")

    assert response.status_code == 404
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["code"] == ErrorCodes.RESOURCE_NOT_FOUND
    assert json_data["error"]["message"] == error_message


async def test_get_conversation_invalid_id_format(client, monkeypatch):
    """
    Test Case 3: Invalid ID Format
    Description: The ID format is technically invalid for the database.
    Expected Outcome: Returns a 400 Bad Request with success: False and the exception message.
    """
    error_message = "InvalidId"  # Simulating database driver exception

    mock_service_setter(None, ValidationError(error_message), monkeypatch)

    response = await client.get(f"{ENDPOINT}/{ID_PREFIX}malformed_id")

    assert response.status_code == 400
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["code"] == ErrorCodes.VALIDATION_FAILED
    assert json_data["error"]["message"] == error_message


async def test_get_conversation_database_connection_error(client, monkeypatch):
    """
    Test Case 4: Database Connection Error
    Description: The get_db() call fails or returns None within the service function.
    Expected Outcome: Returns a 400 Bad Request with success: False and the message "Database connection is not available."
    """
    error_message = "Database connection is not available."

    mock_service_setter(None, DatabaseConnectionError(error_message), monkeypatch)

    response = await client.get(f"{ENDPOINT}/{ID_PREFIX}any_id")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["code"] == ErrorCodes.DATABASE_CONNECTION_ERROR
    assert json_data["error"]["message"] == error_message


async def test_get_conversation_data_transformation_error(client, monkeypatch):
    """
    Test Case 5: Data Transformation Error
    Description: An exception occurs while converting the fetched database document to a Conversation object.
    Expected Outcome: Returns a 400 Bad Request with success: False and the transformation exception message.
    """
    error_message = "Transformation failed"

    mock_service_setter(None, Exception(error_message), monkeypatch)

    response = await client.get(f"{ENDPOINT}/{ID_PREFIX}valid_id")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == error_message


async def test_get_conversation_general_service_exception(client, monkeypatch):
    """
    Test Case 6: General Service Exception
    Description: A generic, unexpected exception occurs during the database query.
    Expected Outcome: Returns a 400 Bad Request with success: False and the exception message.
    """
    error_message = "Unexpected error"

    mock_service_setter(None, Exception(error_message), monkeypatch)

    response = await client.get(f"{ENDPOINT}/{ID_PREFIX}any_id")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == error_message


async def test_get_conversation_correct_response_structure(client, monkeypatch):
    """
    Test Case 7: Correct Response Structure
    Description: Verify that a successful response always contains the expected keys: success and data.
    Expected Outcome: 200 OK with complete JSON structure.
    """
    mock_conversation = create_mock_conversation(1, "Test Conversation")

    mock_service_setter(mock_conversation, None, monkeypatch)

    response = await client.get(f"{ENDPOINT}/{mock_conversation._id}")

    assert response.status_code == 200
    json_data = await response.get_json()

    # Verify keys
    assert "success" in json_data
    assert "data" in json_data

    # Verify types/values
    assert json_data["success"] is True
    assert isinstance(json_data["data"], dict)
