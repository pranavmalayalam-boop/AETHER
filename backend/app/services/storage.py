from dataclasses import dataclass
from typing import Any

from supabase import Client, create_client

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class SignedUrlResult:
    path: str
    signed_url: str
    bucket: str


class StorageService:
    """Server-side object storage helper for Supabase Storage signed uploads and downloads."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Client | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.settings.supabase_url and self.settings.supabase_service_role_key)

    def get_client(self) -> Client:
        if not self.is_configured:
            raise RuntimeError(
                "Supabase storage credentials are not configured (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY)."
            )
        if self._client is None:
            self._client = create_client(
                self.settings.supabase_url,
                self.settings.supabase_service_role_key,
            )
        return self._client

    def create_signed_upload_url(self, object_path: str) -> dict[str, Any]:
        client = self.get_client()
        return client.storage.from_(self.settings.supabase_storage_bucket).create_signed_upload_url(
            object_path
        )

    def create_signed_download_url(self, object_path: str, expires_in: int = 3600) -> SignedUrlResult:
        client = self.get_client()
        res = client.storage.from_(self.settings.supabase_storage_bucket).create_signed_url(
            object_path,
            expires_in,
        )
        signed = res.get("signedURL") or res.get("signedUrl") or ""
        return SignedUrlResult(
            path=object_path,
            signed_url=signed,
            bucket=self.settings.supabase_storage_bucket,
        )
