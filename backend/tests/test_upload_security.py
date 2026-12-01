import pytest

from app.core.security import (
    UploadValidationError,
    build_safe_storage_key,
    sanitize_filename,
    validate_upload_metadata,
)


def test_path_traversal_and_malicious_filenames_rejected() -> None:
    with pytest.raises(UploadValidationError):
        sanitize_filename("../../etc/passwd")
    with pytest.raises(UploadValidationError):
        sanitize_filename("bad\x00file.png")

    key = build_safe_storage_key("mis_123", "ast_456", "uav frame 01.png")
    assert key == "missions/mis_123/ast_456/uav_frame_01.png"


def test_upload_extension_mime_magic_and_size_checks() -> None:
    # Disallowed extension
    with pytest.raises(UploadValidationError):
        validate_upload_metadata("uav_image", "payload.exe", "image/png", 1024)

    # MIME mismatch
    with pytest.raises(UploadValidationError):
        validate_upload_metadata("uav_image", "frame.png", "application/x-msdownload", 1024)

    # Spoofed magic bytes for PNG
    with pytest.raises(UploadValidationError):
        validate_upload_metadata("uav_image", "frame.png", "image/png", 1024, head_bytes=b"NOT_A_PNG_HEADER")

    # Oversized video
    with pytest.raises(UploadValidationError):
        validate_upload_metadata("uav_video", "clip.mp4", "video/mp4", 999 * 1024 * 1024)

    # Valid PNG
    name, sha = validate_upload_metadata(
        "uav_image",
        "valid_frame.png",
        "image/png",
        2048,
        head_bytes=b"\x89PNG\r\n\x1a\n\x00\x00",
    )
    assert name == "valid_frame.png"
    assert len(sha) == 64
