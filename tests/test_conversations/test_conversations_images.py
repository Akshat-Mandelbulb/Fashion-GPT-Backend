from io import BytesIO
from unittest.mock import ANY, AsyncMock, MagicMock, patch

import pytest
from flask import json

from models.conversations_model import Conversation
from models.image_model import (BulkImageUploadResult,
                                ConversationImagesUploadResponse)
from utils.constants import ErrorMessages
from utils.exceptions import InvalidRequestError, ResourceNotFoundError

# Endpoint URL pattern
ENDPOINT = "/api/conversations/{}/images"

@pytest.fixture
def mock_azure_services(monkeypatch):
    """
    Mock all Azure services used in ImagesService.
    """
    # Mock AzureStorageService
    mock_storage = MagicMock()
    mock_storage_instance = MagicMock()
    mock_storage.return_value = mock_storage_instance
    # Setup default returns for storage
    mock_storage_instance.upload_image.return_value = ("test_image_id", "test_blob_name")
    mock_storage_instance.generate_and_upload_thumbnails.return_value = {
        "small": "small_blob", "medium": "medium_blob", "large": "large_blob"
    }
    mock_storage_instance.generate_sas_url.return_value = "http://mock.url/sas"

    monkeypatch.setattr("services.images_service.AzureStorageService", mock_storage)

    # Mock AzureVisionService
    mock_vision = MagicMock()
    mock_vision_instance = MagicMock()
    mock_vision.return_value = mock_vision_instance

    # Setup default returns for vision
    mock_analysis = MagicMock()
    mock_analysis.description = "A test image description"
    mock_analysis.colors = ["red", "blue"]
    mock_analysis.tags = ["fashion", "test"]
    # Make analyze_fashion_image_async an mock
    mock_vision_instance.analyze_fashion_image_async = AsyncMock(return_value=mock_analysis)

    mock_metadata = MagicMock()
    mock_metadata.item_type = "dress"
    mock_metadata.category = "clothing"
    mock_metadata.style = "casual"
    mock_metadata.season = "summer"
    mock_metadata.occasion = "party"
    mock_metadata.material = "cotton"
    mock_metadata.brand = "gucci"
    mock_vision_instance.extract_fashion_metadata.return_value = mock_metadata

    monkeypatch.setattr("services.images_service.AzureVisionService", mock_vision)

    # Mock AzureSearchService
    mock_search = MagicMock()
    mock_search_instance = MagicMock()
    mock_search.return_value = mock_search_instance
    monkeypatch.setattr("services.images_service.AzureSearchService", mock_search)

    return {
        "storage": mock_storage_instance,
        "vision": mock_vision_instance,
        "search": mock_search_instance
    }

@pytest.fixture
def mock_conversation_service(monkeypatch):
    """
    Mock conversation_service.
    """
    mock_service = MagicMock()
    monkeypatch.setattr("services.images_service.conversation_service", mock_service)
    return mock_service

def create_file_storage(filename="test.jpg", content_type="image/jpeg", content=b"fake image content"):
    return (BytesIO(content), filename)

# --- Test Cases ---


def test_upload_conversation_images_success(client, mock_azure_services, mock_conversation_service):
    """
    1. Full Successful Upload
    Request contains a valid conversationId and one or more valid image files. All service calls succeed.
    Expected: 200 OK.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    data = {
        "files": [create_file_storage("img1.jpg"), create_file_storage("img2.png")],
        "designerId": "designer_123"
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data["success"] is True
    assert json_data["data"]["successful"] == 2
    assert json_data["data"]["failed"] == 0
    assert json_data["data"]["conversationId"] == conversation_id

def test_upload_conversation_images_missing_files(client):
    """
    2. Missing 'files' Part
    The request is sent but the required "files" key is missing from request.files.
    Expected: 400 Bad Request.
    """
    conversation_id = "conv_123"
    # No 'files' in data
    data = {
        "designerId": "designer_123"
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    # Flask error handler maps InvalidRequestError to 400
    assert response.status_code == 400
    json_data = response.get_json()
    assert json_data["success"] is False


def test_upload_conversation_images_default_designer_id(client, mock_azure_services, mock_conversation_service):
    """
    3. Designer ID Default Value
    Request is valid but the optional designerId form field is omitted.
    Expected: 200 OK.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="Demo Designer")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    data = {
        "files": [create_file_storage("img1.jpg")]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    # The controller defaults to "Demo Designer" if not provided in form,
    # BUT the service uses conversation.designerId.
    # Test case 11 checks the service usage. This test checks the request handling.
    # Since we mock get_conversation_by_id, we ensure the flow completes.

def test_upload_conversation_images_invalid_conversation_id(client, mock_conversation_service):
    """
    4. Invalid Conversation ID
    Request is valid, but the conversationId does not exist.
    Expected: 404 Not Found.
    """
    conversation_id = "invalid_id"
    mock_conversation_service.get_conversation_by_id.side_effect = ResourceNotFoundError("Conversation not found")

    data = {
        "files": [create_file_storage("img1.jpg")]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 404
    json_data = response.get_json()
    assert json_data["success"] is False


def test_upload_conversation_images_all_files_success(client, mock_azure_services, mock_conversation_service):
    """
    5. All Files Success
    Upload 3 valid images. Mock services to succeed.
    Expected: total: 3, successful: 3, failed: 0.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    # Mock add_conversation_image to verify it's called
    mock_conversation_service.add_conversation_image = MagicMock()

    data = {
        "files": [
            create_file_storage("img1.jpg"),
            create_file_storage("img2.jpg"),
            create_file_storage("img3.jpg")
        ]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()["data"]
    assert json_data["total"] == 3
    assert json_data["successful"] == 3
    assert json_data["failed"] == 0

    # Verify callback called 3 times
    assert mock_conversation_service.add_conversation_image.call_count == 3


def test_upload_conversation_images_invalid_image_type(client, mock_azure_services, mock_conversation_service):
    """
    6. Invalid Image Type
    Upload 3 files: 1 image, 1 PDF, 1 image.
    Expected: total: 3, successful: 2, failed: 1.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    data = {
        "files": [
            create_file_storage("img1.jpg", "image/jpeg"),
            create_file_storage("doc.pdf", "application/pdf"),
            create_file_storage("img2.png", "image/png")
        ]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()["data"]
    assert json_data["total"] == 3
    assert json_data["successful"] == 2
    assert json_data["failed"] == 1

    # Check that the failed one has the correct error
    failed_results = [r for r in json_data["results"] if r["status"] == "failed"]
    assert len(failed_results) == 1
    assert failed_results[0]["filename"] == "doc.pdf"
    assert ErrorMessages.INVALID_IMAGE_TYPE in failed_results[0]["message"]


def test_upload_conversation_images_size_limit_exceeded(client, mock_azure_services, mock_conversation_service):
    """
    7. Image Size Limit Exceeded
    Upload 3 files: 2 small images, 1 image over 10MB.
    Expected: total: 3, successful: 2, failed: 1.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    large_content = b"a" * (10 * 1024 * 1024 + 1) # 10MB + 1 byte

    data = {
        "files": [
            create_file_storage("small1.jpg"),
            create_file_storage("large.jpg", content=large_content),
            create_file_storage("small2.jpg")
        ]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()["data"]
    assert json_data["total"] == 3
    assert json_data["successful"] == 2
    assert json_data["failed"] == 1

    failed_results = [r for r in json_data["results"] if r["status"] == "failed"]
    assert len(failed_results) == 1
    assert failed_results[0]["filename"] == "large.jpg"
    assert ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED in failed_results[0]["message"]


def test_upload_conversation_images_mixed_service_failure(client, mock_azure_services, mock_conversation_service):
    """
    8. Mixed Service Failure
    Upload 3 valid images. Mock the Azure Vision service to fail for the 2nd image only.
    Expected: total: 3, successful: 2, failed: 1.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    # Setup Vision service to fail for the second call
    # We need to control the side_effect of analyze_fashion_image_async
    # It's an AsyncMock, so side_effect can be an iterable of return values or exceptions

    mock_vision = mock_azure_services["vision"]

    # Create a success result
    success_analysis = MagicMock()
    success_analysis.description = "Success"
    success_analysis.colors = []
    success_analysis.tags = []

    # We have 3 files. 1st success, 2nd fail, 3rd success.
    # Note: asyncio.gather runs concurrently, so order is not strictly guaranteed in execution start,
    # but the side_effect iterator is consumed in order of call.
    # Since we await gather, all tasks start.
    # To reliably fail specific file, we might need to inspect the arg, but side_effect iterable is usually enough if processed in batch.
    # However, since it's concurrent, the order they hit the mock might vary?
    # Actually, `[process_single(f) for f in files]` creates coroutines in order.
    # `asyncio.gather` schedules them.
    # Let's try side_effect with exception.

    def side_effect(sas_url):
        if "fail" in sas_url: # We can control sas_url via storage mock or just use a counter
            raise Exception("Service Down")
        return success_analysis

    # Better: Mock storage to return specific blob names/urls based on filename,
    # and then vision to fail based on that URL.
    # But storage.upload_image is called first.

    mock_storage = mock_azure_services["storage"]
    mock_storage.upload_image.side_effect = [
        ("id1", "blob1"), ("id2", "blob_fail"), ("id3", "blob3")
    ]
    mock_storage.generate_sas_url.side_effect = lambda blob, container, expiry_hours: f"http://{blob}"

    mock_vision.analyze_fashion_image_async.side_effect = side_effect

    data = {
        "files": [
            create_file_storage("img1.jpg"),
            create_file_storage("img2.jpg"), # This will get "blob_fail"
            create_file_storage("img3.jpg")
        ]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()["data"]
    assert json_data["total"] == 3
    assert json_data["successful"] == 2
    assert json_data["failed"] == 1

    failed_results = [r for r in json_data["results"] if r["status"] == "failed"]
    assert len(failed_results) == 1
    assert "Service Down" in failed_results[0]["message"]


def test_upload_conversation_images_callback_verification(client, mock_azure_services, mock_conversation_service):
    """
    9. Successful Upload & Callback Verification
    Upload 1 valid image. Mock all service calls to succeed.
    Verify that the callback (add_image_to_conversation_images) is called exactly once with the final search_document data.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation
    mock_conversation_service.add_conversation_image = MagicMock()

    data = {
        "files": [create_file_storage("img1.jpg")]
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200

    # Verify callback
    mock_conversation_service.add_conversation_image.assert_called_once()
    call_args = mock_conversation_service.add_conversation_image.call_args
    assert call_args.kwargs['conversation_id'] == conversation_id
    assert 'image_data' in call_args.kwargs
    assert call_args.kwargs['image_data']['filename'] == "img1.jpg"


def test_upload_conversation_images_filename_fallback(client, mock_azure_services, mock_conversation_service):
    """
    10. Filename Fallback
    Upload a file where file_storage.filename is None.
    The process_single function uses the fallback "unknown" as the filename.
    """
    conversation_id = "conv_123"
    mock_conversation = Conversation(title="Test Conv", designer_id="designer_123")
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    # Create file with None filename
    file_obj = BytesIO(b"content")
    # Werkzeug FileStorage allows filename to be None, but requests/flask test client usually needs a name in the tuple
    # (BytesIO(b"content"), None) might work or default to something.
    # Let's try explicitly passing empty string or None if allowed.

    data = {
        "files": [(file_obj, "", "image/jpeg")] # Empty string is common for "no filename selected"
    }
    # If filename is empty string, the service code: filename = file_storage.filename or "unknown"
    # If file_storage.filename is "", it becomes "unknown".

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()["data"]
    assert json_data["successful"] == 1
    result = json_data["results"][0]
    # The service logic: filename = file_storage.filename or "unknown"
    # If we pass "", it should be "unknown"
    assert result["filename"] == "unknown"


def test_upload_conversation_images_service_data_linkage(client, mock_azure_services, mock_conversation_service):
    """
    11. Service Data Linkage
    Upload a single image.
    The designer_id used in the _process_single_image_logic call must be taken from the fetched conversation object.
    """
    conversation_id = "conv_123"
    expected_designer_id = "real_designer_id"
    mock_conversation = Conversation(title="Test Conv", designer_id=expected_designer_id)
    mock_conversation._id = conversation_id
    mock_conversation_service.get_conversation_by_id.return_value = mock_conversation

    # We need to verify that the search document created has this designer_id
    # We can check the AzureSearchService.index_document call
    mock_search = mock_azure_services["search"]

    data = {
        "files": [create_file_storage("img1.jpg")],
        "designerId": "fake_designer_id" # Should be ignored
    }

    response = client.post(ENDPOINT.format(conversation_id), data=data, content_type='multipart/form-data')

    assert response.status_code == 200

    mock_search.index_document.assert_called_once()
    indexed_doc = mock_search.index_document.call_args[0][0]
    assert indexed_doc["designer_id"] == expected_designer_id
