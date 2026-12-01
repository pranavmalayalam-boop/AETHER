import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine

import app.core.security as security_mod
import app.db.session as db_session
import app.main as main_module
from app.core.config import Settings


@pytest.mark.asyncio
async def test_health_and_security_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    mem_engine = create_engine("sqlite:///:memory:")
    monkeypatch.setattr(db_session, "engine", mem_engine)
    monkeypatch.setattr(
        main_module,
        "check_database_connectivity",
        lambda: db_session.check_database_connectivity(mem_engine),
    )

    transport = ASGITransport(app=main_module.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert "geolocation=()" in response.headers.get("permissions-policy", "")
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"]["connected"] is True


@pytest.mark.asyncio
async def test_optional_api_key_authorization(monkeypatch: pytest.MonkeyPatch) -> None:
    locked_settings = Settings(require_api_key=True, api_access_key="secret-hackathon-key")
    main_module.app.dependency_overrides[security_mod.get_settings] = lambda: locked_settings
    try:
        transport = ASGITransport(app=main_module.app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            denied = await client.post(
                "/api/missions",
                json={
                    "title": "Unauthorized Mission",
                    "disaster_type": "flood",
                    "location_name": "Assam",
                },
            )
            assert denied.status_code == 401
    finally:
        main_module.app.dependency_overrides.clear()
