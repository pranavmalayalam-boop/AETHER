import json
from dataclasses import dataclass
from datetime import datetime, timezone

from app.navic.geodesy import geodesic_distance_meters

DEFAULT_RISK_WEIGHTS: dict[str, float] = {
    "damage_severity": 0.35,
    "people_evidence": 0.25,
    "facility_proximity": 0.15,
    "accessibility": 0.15,
    "resource_gap": 0.10,
}

SEVERITY_SCORES: dict[str, float] = {
    "destroyed": 1.0,
    "severe": 0.85,
    "moderate": 0.55,
    "low": 0.25,
    "none": 0.05,
    "unknown": 0.40,
}


@dataclass(frozen=True)
class ZoneRiskInput:
    zone_name: str
    latitude: float
    longitude: float
    damage_severities: list[str]
    detected_people_count: int
    avg_confidence: float
    nearest_facility_km: float | None
    blocked_road_ratio: float
    available_resource_ratio: float
    hours_since_observation: float


@dataclass(frozen=True)
class ZoneRiskResult:
    zone_name: str
    latitude: float
    longitude: float
    priority_score: float
    priority_category: str
    factor_breakdown: dict[str, float]
    supporting_evidence: str
    explanation: str
    recommended_action: str
    confidence: float


def categorize_priority(score: float) -> str:
    if score >= 75.0:
        return "critical"
    if score >= 50.0:
        return "high"
    if score >= 25.0:
        return "medium"
    return "low"


def score_zone_risk(
    inp: ZoneRiskInput,
    weights: dict[str, float] | None = None,
) -> ZoneRiskResult:
    """
    Compute an explainable 0-100 risk priority score from observable multi-factor evidence.
    Never treats detected people count or score as a verified casualty figure.
    """
    w = weights or DEFAULT_RISK_WEIGHTS

    if inp.damage_severities:
        dmg_vals = [SEVERITY_SCORES.get(s, 0.4) for s in inp.damage_severities]
        damage_factor = min(1.0, (0.7 * max(dmg_vals)) + (0.3 * (sum(dmg_vals) / len(dmg_vals))))
    else:
        damage_factor = 0.2

    # Saturating scale for observed people presence in imagery (not casualty count)
    people_factor = min(1.0, inp.detected_people_count / 12.0)

    # Higher urgency if critical facilities are close (impacted hub) OR very far (isolated)
    if inp.nearest_facility_km is None:
        facility_factor = 0.75
    elif inp.nearest_facility_km <= 3.0:
        facility_factor = 0.85
    elif inp.nearest_facility_km <= 10.0:
        facility_factor = 0.60
    else:
        facility_factor = 0.90

    access_factor = max(0.0, min(1.0, inp.blocked_road_ratio))
    resource_gap_factor = max(0.0, min(1.0, 1.0 - inp.available_resource_ratio))

    raw_weighted = (
        w["damage_severity"] * damage_factor
        + w["people_evidence"] * people_factor
        + w["facility_proximity"] * facility_factor
        + w["accessibility"] * access_factor
        + w["resource_gap"] * resource_gap_factor
    )
    # Mild freshness decay over 72 hours while preserving critical observations
    freshness = max(0.75, 1.0 - (max(0.0, inp.hours_since_observation) / 288.0))
    score = round(min(100.0, max(0.0, raw_weighted * freshness * 100.0)), 2)
    category = categorize_priority(score)

    breakdown = {
        "damage_severity": round(damage_factor * 100.0, 1),
        "people_evidence": round(people_factor * 100.0, 1),
        "facility_proximity": round(facility_factor * 100.0, 1),
        "accessibility_constraint": round(access_factor * 100.0, 1),
        "resource_gap": round(resource_gap_factor * 100.0, 1),
        "freshness_multiplier": round(freshness, 3),
    }

    evidence = (
        f"{len(inp.damage_severities)} damage observation(s), "
        f"{inp.detected_people_count} visual person detection(s) (non-casualty), "
        f"blocked-road ratio {access_factor:.0%}."
    )
    explanation = (
        f"Scored {score}/100 ({category.upper()}) based on {inp.zone_name} damage indicators, "
        f"visual people detections, road constraints, and resource coverage."
    )
    if category == "critical":
        action = "Dispatch swift-water boats/rescue teams and medical units; verify alternate access route."
    elif category == "high":
        action = "Stage rescue team and relief supplies at nearest accessible hub; confirm road passability."
    elif category == "medium":
        action = "Monitor via follow-up UAV pass and allocate standby emergency supplies."
    else:
        action = "Continue periodic satellite/NavIC telemetry monitoring."

    return ZoneRiskResult(
        zone_name=inp.zone_name,
        latitude=inp.latitude,
        longitude=inp.longitude,
        priority_score=score,
        priority_category=category,
        factor_breakdown=breakdown,
        supporting_evidence=evidence,
        explanation=explanation,
        recommended_action=action,
        confidence=round(max(0.35, min(0.98, inp.avg_confidence)), 3),
    )


def nearest_facility_distance_km(
    lat: float,
    lon: float,
    facilities: list[tuple[float, float]],
) -> float | None:
    if not facilities:
        return None
    dists = [
        geodesic_distance_meters(lat, lon, f_lat, f_lon)["distance_m"] / 1000.0
        for f_lat, f_lon in facilities
    ]
    return round(min(dists), 3)


def serialize_factor_breakdown(breakdown: dict[str, float]) -> str:
    return json.dumps(breakdown)


def current_utc() -> datetime:
    return datetime.now(timezone.utc)
