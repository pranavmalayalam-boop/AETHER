from app.db.base import EmergencyResource, RiskAssessment, RoadSegment
from app.services.resource_planner import evaluate_route_status, plan_resource_deployments
from app.services.risk_engine import ZoneRiskInput, categorize_priority, score_zone_risk


def test_risk_scoring_engine_explainable_bounds() -> None:
    res = score_zone_risk(
        ZoneRiskInput(
            zone_name="Morigaon Sector",
            latitude=26.20,
            longitude=91.78,
            damage_severities=["destroyed", "severe"],
            detected_people_count=10,
            avg_confidence=0.91,
            nearest_facility_km=12.5,
            blocked_road_ratio=0.75,
            available_resource_ratio=0.4,
            hours_since_observation=1.0,
        )
    )
    assert 0.0 <= res.priority_score <= 100.0
    assert res.priority_category == "critical"
    assert categorize_priority(10.0) == "low"
    assert "non-casualty" in res.supporting_evidence


def test_resource_planner_and_honest_route_status() -> None:
    flooded_road = RoadSegment(
        id="rd_1",
        name="Lowland Rd",
        start_lat=26.18,
        start_lon=91.74,
        end_lat=26.20,
        end_lon=91.78,
        accessibility_status="flooded_impassable",
        verified_source="satellite_sar",
    )
    assert evaluate_route_status([flooded_road]) == "illustrative_unverified_road"

    zone = RiskAssessment(
        id="rsk_1",
        mission_id="mis_1",
        zone_name="Sector A",
        latitude=26.20,
        longitude=91.78,
        priority_score=88.0,
        priority_category="critical",
        supporting_evidence="test",
        explanation="test",
        recommended_action="dispatch boats",
    )
    boat = EmergencyResource(
        id="res_1",
        name="Swift Boat",
        resource_type="boat",
        quantity_total=3,
        quantity_available=2,
        base_location_name="Dock",
        latitude=26.19,
        longitude=91.75,
        status="available",
    )
    plans = plan_resource_deployments(
        disaster_type="flood",
        risk_zones=[zone],
        resources=[boat],
        roads=[flooded_road],
    )
    assert len(plans) == 1
    assert plans[0].route_status == "illustrative_unverified_road"
    assert plans[0].distance_km > 0
