from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.services.queue import JobQueueService
from app.services.storage import StorageService


def test_storage_requires_credentials_when_unset() -> None:
    svc = StorageService(Settings(supabase_url="", supabase_service_role_key=""))
    assert svc.is_configured is False
    with pytest.raises(RuntimeError):
        svc.create_signed_upload_url("uploads/sample.jpg")


def test_storage_signed_download_url_mocked(mocker) -> None:
    mock_client = MagicMock()
    mock_bucket = mock_client.storage.from_.return_value
    mock_bucket.create_signed_url.return_value = {"signedURL": "https://signed.example/test"}

    svc = StorageService(
        Settings(
            supabase_url="https://example.supabase.co",
            supabase_service_role_key="dummy-key",
            supabase_storage_bucket="aether-media",
        )
    )
    mocker.patch.object(svc, "get_client", return_value=mock_client)
    result = svc.create_signed_download_url("incidents/1/frame.png")
    assert result.signed_url == "https://signed.example/test"
    assert result.bucket == "aether-media"


def test_queue_enqueue_mocked(mocker) -> None:
    mock_job = MagicMock()
    mock_job.id = "job-123"
    mock_queue = MagicMock()
    mock_queue.enqueue.return_value = mock_job

    svc = JobQueueService(Settings())
    mocker.patch.object(svc, "get_queue", return_value=mock_queue)
    job_id = svc.enqueue_task("tasks.vision.inspect_frame", "incidents/1/frame.png")
    assert job_id == "job-123"
