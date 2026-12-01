import json
from dataclasses import dataclass

from app.db.base import EmergencyResource, RiskAssessment, RoadSegment
from app.navic.geodesy import geodesic_distance_meters

DISASTER_RESOURCE_PREFERENCES: dict[str, list[str]] = {
    "flood": ["boat", "rescue_team", "ambulance", "medical_supplies", "food_water", "rescue_equipment"],
    "cyclone": ["rescue_team", "boat", "ambulance", "medical_supplies", "food_water", "rescue_equipment"],
    "earthquake": ["rescue_team", "rescue_equipment", "ambulance", "fire_service", "medical_supplies", "food_water"],
    "landslide": ["rescue_equipment", "rescue_team", "ambulance", "medical_supplies", "food_water"],
    "wildfire": ["fire_service", "ambulance", "rescue_team", "medical_supplies", "food_water"],
    "other": ["rescue_team", "ambulance", "medical_supplies", "food_water", "rescue_equipment"],
}


@dataclass(frozen=True)
class PlannedDeployment:
    resource_id: str
    resource_name: str
    resource_type: str
    risk_assessment_id: str
    quantity_assigned: int
    target_location_name: str
    target_latitude: float
    target_longitude: float
    distance_km: float
    route_status: str
    route_geojson: str
    rationale: str


def evaluate_route_status(roads: list[RoadSegment]) -> str:
    """Assess route passability honestly; never label unverified or flooded roads as safe."""
    if not roads:
        return "illustrative_unverified_road"
    statuses = {r.accessibility_status for r in roads}
    if "flooded_impassable" in statuses or "damaged" in statuses:
        if "accessible" in statuses:
            return "blocked_reroute"
        return "illustrative_unverified_road"
    if statuses == {"accessible"} and all(r.verified_source != "unverified" for r in roads):
        return "recommended_verified"
    return "illustrative_unverified_road"


def plan_resource_deployments(
    *,
    disaster_type: str,
    risk_zones: list[RiskAssessment],
    resources: list[EmergencyResource],
    roads: list[RoadSegment],
    max_recommendations: int = 6,
) -> list[PlannedDeployment]:
    """Recommend emergency resource allocations ranked by risk priority, suitability, and distance."""
    preferred_order = DISASTER_RESOURCE_PREFERENCES.get(
        disaster_type,
        DISASTER_RESOURCE_PREFERENCES["other"],
    )
    order_rank = {rtype: idx for idx, rtype in enumerate(preferred_order)}
    route_status = evaluate_route_status(roads)

    remaining_qty = {r.id: r.quantity_available for r in resources if r.quantity_available > 0}
    sorted_zones = sorted(risk_zones, key=lambda z: z.priority_score, reverse=True)

    recommendations: list[PlannedDeployment] = []
    for zone in sorted_zones:
        if len(recommendations) >= max_recommendations:
            break

        candidates = [r for r in resources if remaining_qty.get(r.id, 0) > 0]
        if not candidates:
            break

        def _candidate_score(res: EmergencyResource) -> tuple[int, float]:
            dist_km = (
                geodesic_distance_meters(res.latitude, res.longitude, zone.latitude, zone.longitude)[
                    "distance_m"
                ]
                / 1000.0
            )
            return (order_rank.get(res.resource_type, 99), dist_km)

        best = min(candidates, key=_candidate_score)
        dist_km = round(
            geodesic_distance_meters(best.latitude, best.longitude, zone.latitude, zone.longitude)[
                "distance_m"
            ]
            / 1000.0,
            2,
        )
        alloc_qty = 1 if best.resource_type in {"ambulance", "fire_service", "rescue_team", "boat"} else min(
            remaining_qty[best.id], 5
        )
        remaining_qty[best.id] -= alloc_qty

        route_geojson = json.dumps(
            {
                "type": "Feature",
                "properties": {
                    "route_status": route_status,
                    "illustrative": route_status != "recommended_verified",
                    "distance_km": dist_km,
                },
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [best.longitude, best.latitude],
                        [zone.longitude, zone.latitude],
                    ],
                },
            }
        )

        advisory = (
            "Verified accessible corridor."
            if route_status == "recommended_verified"
            else "Illustrative geodesic corridor — field/road passability unverified or partially impacted."
        )
        recommendations.append(
            PlannedDeployment(
                resource_id=best.id,
                resource_name=best.name,
                resource_type=best.resource_type,
                risk_assessment_id=zone.id,
                quantity_assigned=alloc_qty,
                target_location_name=zone.zone_name,
                target_latitude=zone.latitude,
                target_longitude=zone.longitude,
                distance_km=dist_km,
                route_status=route_status,
                route_geojson=route_geojson,
                rationale=(
                    f"Assigned {alloc_qty}x {best.name} ({best.resource_type}) to {zone.zone_name} "
                    f"(priority {zone.priority_category.upper()} {zone.priority_score}/100, "
                    f"distance {dist_km} km). {advisory}"
                ),
            )
        )

    return recommendations
