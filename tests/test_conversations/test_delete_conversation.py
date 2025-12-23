from unittest.mock import AsyncMock, MagicMock

import pytest
from quart import json

from services import conversation_service
from utils.constants import ErrorCodes, SuccessMessages
from utils.exceptions import ResourceNotFoundError

ENDPOINT = "/api/conversations"

def mock_delete_service(success: bool, monkeypatch, exception=None):
    """Helper to mock the delete_conversation service method."""
    if exception:
        mock_method = AsyncMock(side_effect=exception)
    else:
        mock_method = AsyncMock(return_value=success)

    monkeypatch.setattr(conversation_service, "delete_conversation", mock_method)
    return mock_method

async def test_delete_conversation_success(client, monkeypatch):
    """
    Test Case 1: Successful Deletion
    Expected: 204 No Content, success: True
    """
    conversation_id = "valid_id"
    mock_service = mock_delete_service(success=True, monkeypatch=monkeypatch)

    response = await client.delete(f"{ENDPOINT}/{conversation_id}")

    assert response.status_code == 204

    # The controller returns a JSON body even with 204
    if response.data:
        json_data = await response.get_json()
        assert json_data["success"] is True
        assert json_data["data"] == SuccessMessages.CONVERSATION_DELETED

    mock_service.assert_called_once_with(conversation_id)

async def test_delete_conversation_not_found(client, monkeypatch):
    """
    Test Case 2: Conversation Not Found
    Expected: 400 Bad Request, success: False, message: "No conversation found"
    """
    conversation_id = "non_existent_id"
    mock_service = mock_delete_service(success=False, exception=ResourceNotFoundError("No conversation found"), monkeypatch=monkeypatch)

    response = await client.delete(f"{ENDPOINT}/{conversation_id}")

    assert response.status_code == 404
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == "No conversation found"
    assert json_data["error"]["code"] == ErrorCodes.RESOURCE_NOT_FOUND

    mock_service.assert_called_once_with(conversation_id)

async def test_delete_conversation_invalid_id(client, monkeypatch):
    """
    Test Case 3: Invalid ID Format
    Expected: 400 Bad Request, success: False, message with exception details
    Note: This tests general exception handling when the service/DB raises an error for invalid input.
    """
    conversation_id = "malformed_id"
    # Simulating a database driver exception for invalid ID
    error_message = "Invalid ID format"
    mock_service = mock_delete_service(success=False, exception=Exception(error_message), monkeypatch=monkeypatch)

    response = await client.delete(f"{ENDPOINT}/{conversation_id}")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert error_message in json_data["error"]["message"]
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

    mock_service.assert_called_once_with(conversation_id)

async def test_delete_conversation_db_connection_error(client, monkeypatch):
    """
    Test Case 4: Database Connection Error
    Expected: 400 Bad Request, success: False, message: "Database connection is not available."
    """
    conversation_id = "any_id"
    error_message = "Database connection is not available."
    mock_service = mock_delete_service(success=False, exception=Exception(error_message), monkeypatch=monkeypatch)

    response = await client.delete(f"{ENDPOINT}/{conversation_id}")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == error_message
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

    mock_service.assert_called_once_with(conversation_id)

async def test_delete_conversation_general_exception(client, monkeypatch):
    """
    Test Case 5: General Service Exception
    Expected: 400 Bad Request, success: False, message with exception details
    """
    conversation_id = "any_id"
    error_message = "Unexpected error"
    mock_service = mock_delete_service(success=False, exception=Exception(error_message), monkeypatch=monkeypatch)

    response = await client.delete(f"{ENDPOINT}/{conversation_id}")

    assert response.status_code == 500
    json_data = await response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == error_message
    assert json_data["error"]["code"] == ErrorCodes.INTERNAL_SERVER_ERROR

    mock_service.assert_called_once_with(conversation_id)

async def test_delete_conversation_verification(client, monkeypatch):
    """
    Test Case 6: Verification of Deletion (Integration-like flow)
    Expected: DELETE returns 204, subsequent GET returns 400 (Not Found)
    """
    conversation_id = "valid_id"

    # 1. Mock DELETE success
    mock_delete = AsyncMock(return_value=True)
    monkeypatch.setattr(conversation_service, "delete_conversation", mock_delete)

    # 2. Perform DELETE
    delete_response = await client.delete(f"{ENDPOINT}/{conversation_id}")
    assert delete_response.status_code == 204

    # 3. Mock GET failure (Not Found)
    # We need to mock get_conversation_by_id to raise an exception
    mock_get = AsyncMock(side_effect=ResourceNotFoundError("Conversation not found"))
    monkeypatch.setattr(conversation_service, "get_conversation_by_id", mock_get)

    # 4. Perform GET
    get_response = await client.get(f"{ENDPOINT}/{conversation_id}")
    assert get_response.status_code == 404
    json_data = await get_response.get_json()
    assert json_data["success"] is False
    assert json_data["error"]["message"] == "Conversation not found"
    assert json_data["error"]["code"] == ErrorCodes.RESOURCE_NOT_FOUND

    # Verify delete_one called on conversations collection
    # Verify delete_conversation service called
    mock_delete.assert_called_once_with(conversation_id)
