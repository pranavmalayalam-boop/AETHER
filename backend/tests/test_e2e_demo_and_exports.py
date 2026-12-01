import csv
import io
import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.db.session as db_session
from app.db.base import Base
from app.main import app
from app.navic.nmea import compute_nmea_checksum
from app.navic.service import evaluate_navic_accuracy, import_nmea_log
from app.services.demo_seed import DEMO_MISSION_ID
from app.services.exports import validate_geojson_payload


@pytest.mark.asyncio
async def test_full_end_to_end_demo_workflow_and_exports(tmp_path: Path) -> None:
    db_file = tmp_path / "e2e_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=test_engine)
    TestSession = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def _override_get_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_session.get_db] = _override_get_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # 1. Reset Demo Flood Mission
            reset_res = await client.post("/api/missions/demo/reset")
            assert reset_res.status_code == 200
            assert reset_res.json()["mission"]["id"] == DEMO_MISSION_ID

            # 2. Verify Dashboard Summary matches unified DB
            sum_res = await client.get(f"/api/dashboard/summary?mission_id={DEMO_MISSION_ID}")
            assert sum_res.status_code == 200
            summary = sum_res.json()
            assert summary["total_detections"] >= 8
            assert summary["navic_status"]["records_count"] >= 3

            # 3. Run 7-Agent Workflow
            agent_run = await client.post(f"/api/agents/run/{DEMO_MISSION_ID}")
            assert agent_run.status_code == 200
            assert agent_run.json()["status"] == "completed"

            execs = await client.get(f"/api/agents/executions?mission_id={DEMO_MISSION_ID}")
            assert execs.status_code == 200
            agent_names = {e["agent_name"] for e in execs.json()}
            assert len(agent_names) == 7

            # 4. Verify GPS Rejection as NavIC Substitute
            nmea_payload = (
                f"$GPGGA,123519.00,2611.13,N,09144.74,E,1,08,0.9,100.0,M,0.0,M,,*"
                f"{compute_nmea_checksum('GPGGA,123519.00,2611.13,N,09144.74,E,1,08,0.9,100.0,M,0.0,M,,')}"
            )
            with TestSession() as db:
                imp = import_nmea_log(db, mission_id=DEMO_MISSION_ID, content=nmea_payload)
                assert imp["imported_count"] == 0
                assert imp["rejected_non_navic"] == 1
                db.commit()

            # 5. Unreferenced mission must report un-evaluated accuracy
            m_res = await client.post(
                "/api/missions",
                json={
                    "title": "Unreferenced Test Mission",
                    "disaster_type": "cyclone",
                    "location_name": "Odisha",
                },
            )
            assert m_res.status_code == 201
            new_mis_id = m_res.json()["id"]
            with TestSession() as db:
                acc_un = evaluate_navic_accuracy(db, new_mis_id)
                assert acc_un["evaluated"] is False
                assert acc_un["message"] == "Accuracy not evaluated — reference coordinates unavailable."

            # 6. CSV Export Validation
            csv_res = await client.get(f"/api/exports/{DEMO_MISSION_ID}/csv")
            assert csv_res.status_code == 200
            rows = list(csv.reader(io.StringIO(csv_res.text)))
            assert rows[0][0] == "Detection ID"
            assert len(rows) >= 9

            # 7. GeoJSON Export Validation
            geo_res = await client.get(f"/api/exports/{DEMO_MISSION_ID}/geojson")
            assert geo_res.status_code == 200
            geo_json = json.loads(geo_res.text)
            assert validate_geojson_payload(geo_json) is True
            assert len(geo_json["features"]) >= 8

            # 8. Mission Report Validation
            rep_res = await client.get(f"/api/exports/{DEMO_MISSION_ID}/report")
            assert rep_res.status_code == 200
            assert "NavIC Positioning" in rep_res.json()["markdown"]
    finally:
        app.dependency_overrides.clear()
