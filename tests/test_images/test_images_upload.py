from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models.analysis_model import FashionAnalysisResult
from utils.constants import ErrorMessages
from utils.exceptions import ResourceNotFoundError, ValidationError

ENDPOINT = "/api/images/upload"

@pytest.fixture
def mock_services():
    with patch("services.images_service.AzureStorageService") as mock_storage_cls, \
         patch("services.images_service.AzureVisionService") as mock_vision_cls, \
         patch("services.images_service.AzureSearchService") as mock_search_cls:

        mock_storage = mock_storage_cls.return_value
        mock_vision = mock_vision_cls.return_value
        mock_search = mock_search_cls.return_value

        yield mock_storage, mock_vision, mock_search

def test_upload_success(client, mock_services):
    mock_storage, mock_vision, mock_search = mock_services

    # Setup mocks
    mock_storage.upload_image.return_value = ("test-image-id", "test-blob-name")
    mock_storage.generate_and_upload_thumbnails.return_value = {
        "small": "small-blob",
        "medium": "medium-blob",
        "large": "large-blob"
    }
    mock_storage.generate_sas_url.side_effect = lambda blob, container, expiry_hours: f"https://mock.url/{container}/{blob}"

    mock_analysis = FashionAnalysisResult(
        description="A beautiful dress",
        detailed_description="A beautiful dress with details",
        tags=["tag1", "tag2"],
        colors=["red", "blue"]
    )
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=mock_analysis)

    mock_metadata = MagicMock()
    mock_metadata.item_type = "dress"
    mock_metadata.category = "apparel"
    mock_metadata.style = "casual"
    mock_metadata.season = "summer"
    mock_metadata.occasion = "party"
    mock_metadata.material = "cotton"
    mock_metadata.brand = "gucci"
    mock_vision.extract_fashion_metadata.return_value = mock_metadata

    data = {
        'file': (BytesIO(b"fake image data"), 'test.jpg'),
        'designerId': 'Designer123'
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data['success'] is True
    assert json_data['data']['imageId'] == "test-image-id"

    # Verify service calls
    mock_storage.upload_image.assert_called_once()
    mock_vision.analyze_fashion_image_async.assert_called_once()
    mock_search.index_document.assert_called_once()

    # Verify search document content
    args, _ = mock_search.index_document.call_args
    search_doc = args[0]
    assert search_doc['designer_id'] == 'Designer123'
    assert search_doc['image_id'] == 'test-image-id'

def test_missing_file_part(client):
    response = client.post(ENDPOINT, data={}, content_type='multipart/form-data')
    # ResourceNotFoundError usually maps to 404
    assert response.status_code in [400, 404]

def test_no_file_selected(client):
    data = {
        'file': (BytesIO(b""), '')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 400 # ValidationError
    # Check if response is JSON or HTML error page. Assuming JSON error handler.
    # If not JSON, we might need to check text.
    if response.is_json:
        json_data = response.get_json()
        # The error message might be nested or just a string depending on error handler
        # Checking if the message is present in the response text is safer if structure is unknown
        assert ErrorMessages.NO_SELECTED_FILE in str(json_data)

def test_invalid_file_type(client):
    data = {
        'file': (BytesIO(b"text content"), 'test.txt')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    if response.is_json:
        json_data = response.get_json()
        assert ErrorMessages.INVALID_IMAGE_TYPE in str(json_data)

def test_file_size_limit_exceeded(client):
    # Create a large file > 10MB
    large_content = b"a" * (10 * 1024 * 1024 + 1)
    data = {
        'file': (BytesIO(large_content), 'large.jpg')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 400
    if response.is_json:
        json_data = response.get_json()
        assert ErrorMessages.IMAGE_SIZE_LIMIT_EXCEEDED in str(json_data)

def test_azure_storage_failure(client, mock_services):
    mock_storage, _, _ = mock_services
    mock_storage.upload_image.side_effect = Exception("Storage Error")

    data = {
        'file': (BytesIO(b"image"), 'test.jpg')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 500

def test_azure_vision_failure(client, mock_services):
    mock_storage, mock_vision, _ = mock_services
    mock_storage.upload_image.return_value = ("id", "blob")
    mock_storage.generate_and_upload_thumbnails.return_value = {'small': 's', 'medium': 'm', 'large': 'l'}
    mock_storage.generate_sas_url.return_value = "url"

    mock_vision.analyze_fashion_image_async.side_effect = Exception("Vision Error")

    data = {
        'file': (BytesIO(b"image"), 'test.jpg')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 500

def test_azure_search_failure(client, mock_services):
    mock_storage, mock_vision, mock_search = mock_services
    mock_storage.upload_image.return_value = ("id", "blob")
    mock_storage.generate_and_upload_thumbnails.return_value = {'small': 's', 'medium': 'm', 'large': 'l'}
    mock_storage.generate_sas_url.return_value = "url"

    mock_analysis = FashionAnalysisResult(
        description="desc",
        detailed_description="desc",
        tags=[],
        colors=[]
    )
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=mock_analysis)
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    mock_search.index_document.side_effect = Exception("Search Error")

    data = {
        'file': (BytesIO(b"image"), 'test.jpg')
    }
    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')
    assert response.status_code == 500

def test_designer_id_default(client, mock_services):
    mock_storage, mock_vision, mock_search = mock_services
    mock_storage.upload_image.return_value = ("id", "blob")
    mock_storage.generate_and_upload_thumbnails.return_value = {'small': 's', 'medium': 'm', 'large': 'l'}
    mock_storage.generate_sas_url.return_value = "url"

    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc",
        detailed_description="desc",
        tags=[],
        colors=[]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'file': (BytesIO(b"image"), 'test.jpg')
        # No designerId
    }
    client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    args, _ = mock_search.index_document.call_args
    assert args[0]['designer_id'] == "Demo Designer"

def test_minimal_metadata(client, mock_services):
    mock_storage, mock_vision, mock_search = mock_services
    mock_storage.upload_image.return_value = ("id", "blob")
    mock_storage.generate_and_upload_thumbnails.return_value = {'small': 's', 'medium': 'm', 'large': 'l'}
    mock_storage.generate_sas_url.return_value = "url"

    mock_analysis = FashionAnalysisResult(
        description="desc",
        detailed_description="desc",
        tags=[],
        colors=[]
    )
    # Simulate None for colors/tags if needed, but dataclass expects lists.
    # The test expects 'unknown' for colors if they are empty/None.
    # If we pass empty list, join returns empty string.
    # ImagesController: colors_str = ', '.join(analysis.colors) if analysis.colors else 'unknown'
    # If analysis.colors is [], it is truthy? No, empty list is falsy in Python.
    # So if analysis.colors = [], colors_str = 'unknown'. Correct.
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=mock_analysis)

    mock_metadata = MagicMock()
    mock_metadata.item_type = None
    mock_metadata.category = None
    mock_metadata.style = None
    mock_metadata.season = None
    mock_metadata.occasion = None
    mock_metadata.material = None
    mock_metadata.brand = None
    mock_vision.extract_fashion_metadata.return_value = mock_metadata

    data = {
        'file': (BytesIO(b"image"), 'test.jpg')
    }
    client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    args, _ = mock_search.index_document.call_args
    doc = args[0]
    assert doc['colors'] == 'unknown'
    assert doc['tags'] == ''
