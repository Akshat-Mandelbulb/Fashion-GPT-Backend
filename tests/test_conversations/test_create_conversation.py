from unittest.mock import MagicMock

import pytest
from flask import json

import services.conversation_service as conversation_service
from models.conversations_model import Conversation
from src import config

ENDPOINT = "/api/conversations"


def mock_create_conversation_service(title, designer_id, monkeypatch):
    """
    Helper to mock the create_conversation service method.
    Returns the mock object so we can assert calls on it.
    """
    # Create a real Conversation object to return, so toDict works
    # We use defaults if None is passed, mimicking the model/service logic roughly
    # or we just trust the arguments passed to the mock for the return value.

    # However, the service logic is:
    # new_conversation = Conversation(title=title, designerId=designerId)
    # So we should return a Conversation object with those values.

    ret_title = title if title is not None else "New Chat"
    ret_designer_id = designer_id if designer_id is not None else "Demo Designer"

    mock_conversation = Conversation(title=ret_title, designerId=ret_designer_id)

    # If we need to simulate timestamps being set (which they are in __init__), they are already there.

    mock_service = MagicMock(return_value=mock_conversation)
    monkeypatch.setattr(conversation_service, "create_conversation", mock_service)
    return mock_service


def test_create_conversation_all_fields(client, monkeypatch):
    """
    1. All Fields Provided
    Request: { "title": "My New Project", "designerId": "user123" }
    Expected: 201 Created, returns object with provided title and designerId.
    """
    payload = {"title": "My New Project", "designerId": "user123"}

    mock_service = mock_create_conversation_service(payload["title"], payload["designerId"], monkeypatch)

    response = client.post(ENDPOINT, json=payload)

    assert response.status_code == 201
    data = response.get_json()
    assert data["success"] is True
    assert data["data"]["title"] == payload["title"]
    assert data["data"]["designerId"] == payload["designerId"]
    assert "id" in data["data"]

    mock_service.assert_called_once_with(title=payload["title"], designerId=payload["designerId"])


def test_create_conversation_minimum_fields(client, monkeypatch):
    """
    2. Minimum Fields Provided
    Request: {}
    Expected: 201 Created, returns object with default values.
    """

    # Service receives None for both
    mock_service = mock_create_conversation_service(None, None, monkeypatch)

    response = client.post(ENDPOINT, json={})

    assert response.status_code == 201
    data = response.get_json()
    assert data["data"]["title"] == "New Chat"
    assert data["data"]["designerId"] == "Demo Designer"

    mock_service.assert_called_once_with(title=None, designerId=None)


def test_create_conversation_title_only(client, monkeypatch):
    """
    3. Title Only Provided
    Request: { "title": "Chat with Support" }
    Expected: 201 Created, custom title, default designerId.
    """
    payload = {"title": "Chat with Support"}

    mock_service = mock_create_conversation_service(payload["title"], None, monkeypatch)

    response = client.post(ENDPOINT, json=payload)

    assert response.status_code == 201
    data = response.get_json()
    assert data["data"]["title"] == payload["title"]
    assert data["data"]["designerId"] == "Demo Designer"

    mock_service.assert_called_once_with(title=payload["title"], designerId=None)


def test_create_conversation_designer_id_only(client, monkeypatch):
    """
    4. Designer ID Only Provided
    Request: { "designerId": "admin456" }
    Expected: 201 Created, custom designerId, default title.
    """
    payload = {"designerId": "admin456"}

    mock_service = mock_create_conversation_service(None, payload["designerId"], monkeypatch)

    response = client.post(ENDPOINT, json=payload)

    assert response.status_code == 201
    data = response.get_json()
    assert data["data"]["title"] == "New Chat"
    assert data["data"]["designerId"] == payload["designerId"]

    mock_service.assert_called_once_with(title=None, designerId=payload["designerId"])


def test_create_conversation_timestamps(client, monkeypatch):
    """
    5. Correct Timestamps
    Verify createdAt and updatedAt are present.
    """
    payload = {"title": "Time Check"}
    mock_service = mock_create_conversation_service(payload["title"], None, monkeypatch)

    response = client.post(ENDPOINT, json=payload)

    assert response.status_code == 201
    data = response.get_json()["data"]
    assert "createdAt" in data
    assert "updatedAt" in data
    assert isinstance(data["createdAt"], int)
    assert isinstance(data["updatedAt"], int)


def test_create_conversation_no_json_body(client):
    """
    6. No JSON Body
    Request without Content-Type application/json or invalid JSON.
    Expected: 400 Bad Request.
    """
    # Sending plain text instead of JSON
    response = client.post(ENDPOINT, data="Invalid JSON", content_type="text/plain")

    # The controller calls request.get_json().
    # If content_type is not application/json, get_json() might return None (if silent=True) or raise error.
    # Flask default get_json() returns None if not application/json unless force=True.
    # However, if it returns None, requestData.get(...) might fail if requestData is None.
    # Let's see how the controller handles it:
    # requestData = request.get_json()
    # if requestData is None (which it is if parsing fails or wrong content type),
    # requestData.get("title") will raise AttributeError: 'NoneType' object has no attribute 'get'
    # The try-except block in controller should catch this.

    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    # The message might vary depending on exactly where it failed, but usually "400 Bad Request" or exception str.
    # We just check it failed.


def test_create_conversation_db_connection_error(client, monkeypatch):
    """
    7. Database Connection Error
    Service raises "Database connection is not available."
    Expected: 400 Bad Request.
    """
    mock_service = MagicMock(side_effect=Exception("Database connection is not available."))
    monkeypatch.setattr(conversation_service, "create_conversation", mock_service)

    response = client.post(ENDPOINT, json={})

    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "Database connection is not available." in data["message"]


def test_create_conversation_db_write_error(client, monkeypatch):
    """
    8. Database Write Error
    Service raises a database exception.
    """
    mock_service = MagicMock(side_effect=Exception("DB Write Fail"))
    monkeypatch.setattr(conversation_service, "create_conversation", mock_service)

    response = client.post(ENDPOINT, json={"title": "DB Write Fail"})

    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "DB Write Fail" in data["message"]


def test_create_conversation_validation_error(client, monkeypatch):
    """
    9. Document Validation Error
    Service raises validation exception.
    """
    mock_service = MagicMock(side_effect=Exception("Invalid Data"))
    monkeypatch.setattr(conversation_service, "create_conversation", mock_service)

    response = client.post(ENDPOINT, json={"title": "Invalid Data"})

    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "Invalid Data" in data["message"]


def test_create_conversation_general_exception(client, monkeypatch):
    """
    10. General Service Exception
    """
    mock_service = MagicMock(side_effect=Exception("Unexpected Error"))
    monkeypatch.setattr(conversation_service, "create_conversation", mock_service)

    response = client.post(ENDPOINT, json={"title": "Unexpected Error"})

    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "Unexpected Error" in data["message"]


def test_create_conversation_response_structure(client, monkeypatch):
    """
    11. Correct Response Structure
    Verify success and data keys.
    """
    mock_create_conversation_service("Structure Check", None, monkeypatch)

    response = client.post(ENDPOINT, json={"title": "Structure Check"})

    assert response.status_code == 201
    data = response.get_json()
    assert "success" in data
    assert "data" in data
    assert data["success"] is True


def test_create_conversation_todict_check(client, monkeypatch):
    """
    12. toDict Output Check
    Verify id is present and _id is not.
    """
    mock_create_conversation_service("Dict Check", None, monkeypatch)

    response = client.post(ENDPOINT, json={"title": "Dict Check"})

    assert response.status_code == 201
    data = response.get_json()["data"]
    assert "id" in data
    assert "_id" not in data
