import hashlib
import hmac
import re
import time
from collections import defaultdict, deque
from pathlib import PurePosixPath
from typing import Callable

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import Settings, get_settings

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_API_KEY_HEADER = APIKeyHeader(name="X-AETHER-API-Key", auto_error=False)

ALLOWED_UPLOAD_RULES: dict[str, dict[str, object]] = {
    "satellite_imagery": {
        "extensions": {".tif", ".tiff", ".png", ".jpg", ".jpeg", ".webp"},
        "mimes": {"image/tiff", "image/png", "image/jpeg", "image/webp"},
        "max_bytes": 50 * 1024 * 1024,
    },
    "uav_image": {
        "extensions": {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"},
        "mimes": {"image/png", "image/jpeg", "image/webp", "image/tiff"},
        "max_bytes": 25 * 1024 * 1024,
    },
    "historical_imagery": {
        "extensions": {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"},
        "mimes": {"image/png", "image/jpeg", "image/webp", "image/tiff"},
        "max_bytes": 50 * 1024 * 1024,
    },
    "before_after_pair": {
        "extensions": {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"},
        "mimes": {"image/png", "image/jpeg", "image/webp", "image/tiff"},
        "max_bytes": 50 * 1024 * 1024,
    },
    "uav_video": {
        "extensions": {".mp4", ".mov", ".avi", ".mkv", ".webm"},
        "mimes": {"video/mp4", "video/quicktime", "video/x-msvideo", "video/x-matroska", "video/webm"},
        "max_bytes": 250 * 1024 * 1024,
    },
    "geojson": {
        "extensions": {".geojson", ".json"},
        "mimes": {"application/geo+json", "application/json", "text/plain"},
        "max_bytes": 10 * 1024 * 1024,
    },
    "csv": {
        "extensions": {".csv"},
        "mimes": {"text/csv", "application/csv", "text/plain"},
        "max_bytes": 10 * 1024 * 1024,
    },
    "navic_log": {
        "extensions": {".nmea", ".txt", ".log", ".obs", ".nav", ".rnx", ".26o", ".26n"},
        "mimes": {"text/plain", "application/octet-stream"},
        "max_bytes": 15 * 1024 * 1024,
    },
}

_MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
    ".tif": (b"II*\x00", b"MM\x00*"),
    ".tiff": (b"II*\x00", b"MM\x00*"),
    ".webp": (b"RIFF",),
}


class UploadValidationError(ValueError):
    """Raised when an uploaded file or upload metadata fails security validation."""


def sanitize_filename(filename: str) -> str:
    """Strip path segments and dangerous characters to prevent path traversal."""
    if not filename or "\x00" in filename:
        raise UploadValidationError("Invalid or empty filename.")
    # Reject explicit traversal patterns before normalizing
    if ".." in filename or "/" in filename or "\\" in filename:
        base = filename.replace("\\", "/").split("/")[-1]
        if not base or ".." in filename:
            raise UploadValidationError("Path traversal characters are not permitted in filenames.")
    cleaned = _SAFE_NAME_RE.sub("_", filename.strip())
    cleaned = cleaned.lstrip(".")
    if not cleaned or len(cleaned) > 180:
        raise UploadValidationError("Filename is invalid or exceeds 180 characters.")
    return cleaned


def build_safe_storage_key(mission_id: str, asset_id: str, filename: str) -> str:
    """Build a canonical object-storage path free of traversal segments."""
    safe_mission = _SAFE_NAME_RE.sub("", mission_id)
    safe_asset = _SAFE_NAME_RE.sub("", asset_id)
    safe_file = sanitize_filename(filename)
    if not safe_mission or not safe_asset:
        raise UploadValidationError("Invalid mission or asset identifier for storage key.")
    return str(PurePosixPath("missions") / safe_mission / safe_asset / safe_file)


def validate_upload_metadata(
    asset_type: str,
    filename: str,
    mime_type: str,
    file_size_bytes: int,
    head_bytes: bytes | None = None,
) -> tuple[str, str]:
    """Validate extension, MIME type, size limit, and optional magic bytes."""
    rules = ALLOWED_UPLOAD_RULES.get(asset_type)
    if rules is None:
        raise UploadValidationError(f"Unsupported asset_type '{asset_type}'.")

    safe_name = sanitize_filename(filename)
    ext = "." + safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
    allowed_exts: set[str] = rules["extensions"]  # type: ignore[assignment]
    allowed_mimes: set[str] = rules["mimes"]  # type: ignore[assignment]
    max_bytes: int = rules["max_bytes"]  # type: ignore[assignment]

    if ext not in allowed_exts:
        raise UploadValidationError(
            f"File extension '{ext or 'none'}' is not allowed for asset_type '{asset_type}'."
        )
    normalized_mime = mime_type.split(";")[0].strip().lower()
    if normalized_mime not in allowed_mimes:
        raise UploadValidationError(
            f"MIME type '{normalized_mime}' is not permitted for asset_type '{asset_type}'."
        )
    if file_size_bytes <= 0 or file_size_bytes > max_bytes:
        raise UploadValidationError(
            f"File size {file_size_bytes} bytes is outside allowed range (1..{max_bytes})."
        )

    if head_bytes is not None and ext in _MAGIC_SIGNATURES:
        signatures = _MAGIC_SIGNATURES[ext]
        if not any(head_bytes.startswith(sig) for sig in signatures):
            raise UploadValidationError(
                f"File header bytes do not match declared extension '{ext}'."
            )

    sha256 = hashlib.sha256(head_bytes or safe_name.encode("utf-8")).hexdigest()
    return safe_name, sha256


def require_operator_access(
    api_key: str | None = Depends(_API_KEY_HEADER),
    settings: Settings = Depends(get_settings),
) -> str:
    """Enforce API key authentication when REQUIRE_API_KEY=true; otherwise label operator as local-dev."""
    if not settings.require_api_key:
        return "operator:local-dev"
    expected = settings.api_access_key
    if not expected or not api_key or not hmac.compare_digest(api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-AETHER-API-Key credential.",
        )
    return "operator:authenticated"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach security headers and explicitly disable browser geolocation permissions."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        # NavIC architecture policy: explicitly block browser geolocation API
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Lightweight sliding-window IP rate limiter for API protection."""

    def __init__(self, app, max_requests_per_minute: int = 300) -> None:
        super().__init__(app)
        self.max_requests = max(30, max_requests_per_minute)
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        cutoff = now - 60.0
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return Response(
                content='{"detail":"Rate limit exceeded. Retry shortly."}',
                status_code=429,
                media_type="application/json",
            )
        bucket.append(now)
        response = await call_next(request)
        response.headers["X-RateLimit-Remaining"] = str(max(0, self.max_requests - len(bucket)))
        return response
