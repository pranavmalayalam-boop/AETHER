import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine

import app.db.session as db_session
import app.main as main_module


@pytest.mark.asyncio
async def test_health_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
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
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "AETHER"
    assert data["database"]["connected"] is True
