from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models.analysis_model import FashionAnalysisResult
from models.image_model import BulkImageUploadResult, BulkUploadResponse
from utils.constants import ErrorCodes, ErrorMessages

ENDPOINT = "/api/images/bulk-upload"

@pytest.fixture
def mock_services():
    with patch("services.images_service.AzureStorageService") as mock_storage_cls, \
         patch("services.images_service.AzureVisionService") as mock_vision_cls, \
         patch("services.images_service.AzureSearchService") as mock_search_cls:

        mock_storage = mock_storage_cls.return_value
        mock_vision = mock_vision_cls.return_value
        mock_search = mock_search_cls.return_value

        # Set default return value for generate_sas_url to avoid MagicMock serialization errors
        mock_storage.generate_sas_url.return_value = "http://mock.url"

        yield mock_storage, mock_vision, mock_search

def test_no_files_provided(client, mock_services):
    """
    Test Case 1: No Files Provided
    The request is sent, but the "files" list is empty.
    Expected: 400 Bad Request, {"detail": "No files provided"}
    """
    response = client.post(ENDPOINT, data={}, content_type='multipart/form-data')

    assert response.status_code == 400
    json_data = response.get_json()
    assert json_data['error']["code"] == ErrorCodes.INVALID_REQUEST
    assert json_data['error']["message"] == ErrorMessages.NO_SELECTED_FILE

def test_successful_bulk_upload(client, mock_services):
    """
    Test Case 2: Successful Bulk Upload
    Request contains two or more valid image files.
    Expected: 200 OK, {"success": True, "data": response}
    """
    mock_storage, mock_vision, mock_search = mock_services

    # Setup mocks
    mock_storage.upload_image.side_effect = [("id1", "blob1"), ("id2", "blob2")]
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}
    mock_storage.generate_sas_url.return_value = "http://mock.url"

    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc", detailed_description="details", tags=["tag"], colors=["red"]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [
            (BytesIO(b"img1"), 'img1.jpg'),
            (BytesIO(b"img2"), 'img2.jpg')
        ],
        'designerId': 'Designer123'
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()
    assert json_data['success'] is True
    assert json_data['data']['total'] == 2
    assert json_data['data']['successful'] == 2
    assert json_data['data']['failed'] == 0

def test_designer_id_default_value(client, mock_services):
    """
    Test Case 3: Designer ID Default Value
    Request is valid but the designer_id form field is omitted.
    Expected: 200 OK, designer_id used is "Demo Designer"
    """
    mock_storage, mock_vision, mock_search = mock_services

    mock_storage.upload_image.return_value = ("id1", "blob1")
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc", detailed_description="details", tags=["tag"], colors=["red"]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [(BytesIO(b"img1"), 'img1.jpg')]
    }

    client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    # Verify designer_id in search index call
    args, _ = mock_search.index_document.call_args
    assert args[0]['designer_id'] == "Demo Designer"

def test_invalid_image_type(client, mock_services):
    """
    Test Case 4: Invalid Image Type
    Uploading a file (e.g., a .pdf) where content_type is not an image.
    Expected: Validation error in results for that file.
    """
    # Note: The requirement says "Failure Point / Expected Exception: ValidationError".
    # But for bulk upload, usually we want partial success/failure unless the *entire* request is invalid.
    # However, Test Case 7 implies "2 results with status: 'failed'".
    # So the endpoint should NOT raise 400 for individual file errors, but return them in the response.
    # Wait, Test Case 4 says "Failure Point / Expected Exception: ValidationError... Expected Result in BulkUploadResponse.results: status: 'failed'..."
    # This implies the exception is caught and added to results.

    data = {
        'files': [(BytesIO(b"pdf"), 'doc.pdf')]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()
    results = json_data['data']['results']
    assert len(results) == 1
    assert results[0]['status'] == 'failed'
    assert ErrorMessages.INVALID_IMAGE_TYPE in results[0]['message']

def test_empty_filename(client, mock_services):
    """
    Test Case 5: Empty Filename
    A file object exists, but file.filename is None or empty.
    Expected: Validation error in results.
    """
    data = {
        'files': [(BytesIO(b"img"), '')]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    assert response.status_code == 200
    json_data = response.get_json()
    results = json_data['data']['results']
    assert len(results) == 1
    assert results[0]['status'] == 'failed'
    assert ErrorMessages.INVALID_IMAGE_TYPE in results[0]['message']

def test_all_files_success(client, mock_services):
    """
    Test Case 6: All Files Success
    Upload 3 valid images.
    Expected: total: 3, successful: 3, failed: 0.
    """
    mock_storage, mock_vision, mock_search = mock_services

    mock_storage.upload_image.side_effect = [("id1", "b1"), ("id2", "b2"), ("id3", "b3")]
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc", detailed_description="details", tags=["tag"], colors=["red"]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [
            (BytesIO(b"1"), '1.jpg'),
            (BytesIO(b"2"), '2.jpg'),
            (BytesIO(b"3"), '3.jpg')
        ]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    json_data = response.get_json()
    data_res = json_data['data']
    assert data_res['total'] == 3
    assert data_res['successful'] == 3
    assert data_res['failed'] == 0
    for res in data_res['results']:
        assert res['status'] == 'success'

def test_all_files_fail_validation(client, mock_services):
    """
    Test Case 7: All Files Fail (Validation)
    Upload 3 files: 1 image (fail?), 1 PDF, 1 image with no filename.
    Wait, the description says "1 image, 1 PDF, 1 image with no filename".
    And expected: "total: 3, successful: 1, failed: 2".
    BUT the test case name is "All Files Fail (Validation)".
    Let's stick to the description: "1 image, 1 PDF, 1 image with no filename".
    Actually, if 1 is a valid image, it should succeed?
    Ah, maybe the "1 image" is meant to be invalid too?
    "Upload 3 files: 1 image, 1 PDF, 1 image with no filename." -> "successful: 1, failed: 2".
    So 1 succeeds, 2 fail.
    The title "All Files Fail" seems slightly misleading if one succeeds, or maybe I misread.
    "Test Case 7: All Files Fail (Validation)" -> Description: "Upload 3 files: 1 image, 1 PDF, 1 image with no filename." -> Expected: "successful: 1, failed: 2".
    Okay, I will implement exactly as described: 1 valid, 1 PDF, 1 no filename.
    """
    mock_storage, mock_vision, mock_search = mock_services

    # Setup for the one successful image
    mock_storage.upload_image.return_value = ("id1", "b1")
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc", detailed_description="details", tags=["tag"], colors=["red"]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [
            (BytesIO(b"valid"), 'valid.jpg'),
            (BytesIO(b"pdf"), 'invalid.pdf'),
            (BytesIO(b"nofile"), '')
        ]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    json_data = response.get_json()
    data_res = json_data['data']
    assert data_res['total'] == 3
    assert data_res['successful'] == 1
    assert data_res['failed'] == 2

    results = data_res['results']
    assert results[0]['status'] == 'success'
    assert results[1]['status'] == 'failed' # PDF
    assert results[2]['status'] == 'failed' # No filename

def test_all_files_fail_service_error(client, mock_services):
    """
    Test Case 8: All Files Fail (Service Error)
    Upload 3 valid images. Mock Azure Storage to raise exception for all.
    Expected: total: 3, successful: 0, failed: 3.
    """
    mock_storage, _, _ = mock_services
    mock_storage.upload_image.side_effect = Exception("Storage Error")

    data = {
        'files': [
            (BytesIO(b"1"), '1.jpg'),
            (BytesIO(b"2"), '2.jpg'),
            (BytesIO(b"3"), '3.jpg')
        ]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    json_data = response.get_json()
    data_res = json_data['data']
    assert data_res['total'] == 3
    assert data_res['successful'] == 0
    assert data_res['failed'] == 3
    for res in data_res['results']:
        assert res['status'] == 'failed'
        assert "Storage Error" in res['message']

def test_mixed_success_failure(client, mock_services):
    """
    Test Case 9: Mixed Success/Failure
    Upload 5 files: 2 successful, 1 fails validation, 2 fail service error.
    """
    mock_storage, mock_vision, mock_search = mock_services

    # 5 files:
    # 1. Success
    # 2. Success
    # 3. Validation Fail (PDF)
    # 4. Service Fail
    # 5. Service Fail

    # We need to configure mocks carefully.
    # upload_image will be called for files 1, 2, 4, 5. (File 3 fails validation before service call?)
    # Assuming validation happens before service call.
    # So upload_image called 4 times.
    # 1 -> Success
    # 2 -> Success
    # 4 -> Fail
    # 5 -> Fail

    mock_storage.upload_image.side_effect = [
        ("id1", "b1"), # File 1
        ("id2", "b2"), # File 2
        Exception("Service Error 1"), # File 4
        Exception("Service Error 2")  # File 5
    ]
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}
    mock_vision.analyze_fashion_image_async = AsyncMock(return_value=FashionAnalysisResult(
        description="desc", detailed_description="details", tags=["tag"], colors=["red"]
    ))
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [
            (BytesIO(b"1"), '1.jpg'),
            (BytesIO(b"2"), '2.jpg'),
            (BytesIO(b"3"), '3.pdf'), # Invalid type
            (BytesIO(b"4"), '4.jpg'),
            (BytesIO(b"5"), '5.jpg')
        ]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    json_data = response.get_json()
    data_res = json_data['data']
    assert data_res['total'] == 5
    assert data_res['successful'] == 2
    assert data_res['failed'] == 3

    results = data_res['results']
    assert results[0]['status'] == 'success'
    assert results[1]['status'] == 'success'
    assert results[2]['status'] == 'failed' # Validation
    assert results[3]['status'] == 'failed' # Service
    assert results[4]['status'] == 'failed' # Service

def test_single_service_failure_point(client, mock_services):
    """
    Test Case 10: Single Service Failure Point
    Upload 2 files. Vision service fails for the second file only.
    Expected: total: 2, successful: 1, failed: 1.
    """
    mock_storage, mock_vision, mock_search = mock_services

    mock_storage.upload_image.return_value = ("id", "blob")
    mock_storage.generate_and_upload_thumbnails.return_value = {"small": "s", "medium": "m", "large": "l"}

    # Vision analysis called twice. First success, second fail.
    # Vision analysis called twice. First success, second fail.
    async def success_result(*args, **kwargs):
        return FashionAnalysisResult(description="desc", detailed_description="details", tags=["tag"], colors=["red"])

    mock_vision.analyze_fashion_image_async.side_effect = [
        success_result(),
        Exception("Vision Error")
    ]
    mock_vision.extract_fashion_metadata.return_value = MagicMock()

    data = {
        'files': [
            (BytesIO(b"1"), '1.jpg'),
            (BytesIO(b"2"), '2.jpg')
        ]
    }

    response = client.post(ENDPOINT, data=data, content_type='multipart/form-data')

    json_data = response.get_json()
    data_res = json_data['data']
    assert data_res['total'] == 2
    assert data_res['successful'] == 1
    assert data_res['failed'] == 1

    results = data_res['results']
    assert results[0]['status'] == 'success'
    assert results[1]['status'] == 'failed'
    assert "Vision Error" in results[1]['message']
