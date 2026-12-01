import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from 'react-leaflet';
import type { GeospatialLayers } from '../../lib/api';

interface DisasterMapProps {
  layers: GeospatialLayers;
  center?: [number, number];
  zoom?: number;
  heightClass?: string;
  showDetections?: boolean;
  showDamages?: boolean;
  showFacilities?: boolean;
  showRoads?: boolean;
  showRiskZones?: boolean;
  showResources?: boolean;
  onSelectCoord?: (lat: number, lon: number) => void;
}

const ROAD_COLORS: Record<string, string> = {
  accessible: '#10b981',
  partially_blocked: '#f59e0b',
  flooded_impassable: '#ef4444',
  damaged: '#f97316',
  unverified: '#94a3b8',
};

const RISK_COLORS: Record<string, string> = {
  critical: '#ef4444',
  high: '#f59e0b',
  medium: '#38bdf8',
  low: '#10b981',
};

export function DisasterMap({
  layers,
  center = [26.1855, 91.765],
  zoom = 12,
  heightClass = 'h-[420px]',
  showDetections = true,
  showDamages = true,
  showFacilities = true,
  showRoads = true,
  showRiskZones = true,
  showResources = true,
  onSelectCoord,
}: DisasterMapProps) {
  return (
    <div
      className={`w-full overflow-hidden rounded-xl border border-slate-800 ${heightClass}`}
      aria-label="Interactive Disaster Geospatial Map (NavIC & Mission Data Only)"
    >
      <MapContainer center={center} zoom={zoom} className="h-full w-full">
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {showRoads &&
          layers.roads.map((road) => (
            <Polyline
              key={road.id}
              positions={[
                [road.start_lat, road.start_lon],
                [road.end_lat, road.end_lon],
              ]}
              pathOptions={{
                color: ROAD_COLORS[road.accessibility_status] || '#94a3b8',
                weight: 4,
                dashArray: road.accessibility_status === 'unverified' ? '6 6' : undefined,
              }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>{road.name}</strong>
                  <div>Status: {road.accessibility_status.replaceAll('_', ' ').toUpperCase()}</div>
                  <div>Source: {road.verified_source}</div>
                </div>
              </Popup>
            </Polyline>
          ))}

        {showRiskZones &&
          layers.risk_zones.map((zone) => (
            <CircleMarker
              key={zone.id}
              center={[zone.latitude, zone.longitude]}
              radius={18}
              pathOptions={{
                color: RISK_COLORS[zone.priority_category] || '#f59e0b',
                fillOpacity: 0.22,
                weight: 2,
              }}
              eventHandlers={{
                click: () => onSelectCoord?.(zone.latitude, zone.longitude),
              }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>{zone.zone_name}</strong>
                  <div>
                    Risk: {zone.priority_category.toUpperCase()} ({zone.priority_score}/100)
                  </div>
                  <div>{zone.recommended_action}</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {showDetections &&
          layers.detections.map((det) => (
            <CircleMarker
              key={det.id}
              center={[det.latitude, det.longitude]}
              radius={6}
              pathOptions={{ color: '#38bdf8', fillOpacity: 0.85 }}
              eventHandlers={{
                click: () => onSelectCoord?.(det.latitude, det.longitude),
              }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>Detection: {det.object_class.toUpperCase()}</strong>
                  <div>Confidence: {(det.confidence * 100).toFixed(1)}%</div>
                  <div>Damage: {det.damage_category}</div>
                  <div>Provenance: {det.provenance}</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {showDamages &&
          layers.damages.map((dmg) => (
            <CircleMarker
              key={dmg.id}
              center={[dmg.latitude, dmg.longitude]}
              radius={8}
              pathOptions={{ color: '#f97316', fillOpacity: 0.7 }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>Damage ({dmg.target_type})</strong>
                  <div>Severity: {dmg.severity.toUpperCase()}</div>
                  <div>Verification: {dmg.verification_status}</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {showFacilities &&
          layers.facilities.map((fac) => (
            <CircleMarker
              key={fac.id}
              center={[fac.latitude, fac.longitude]}
              radius={7}
              pathOptions={{ color: '#10b981', fillOpacity: 0.9 }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>{fac.name}</strong>
                  <div>Type: {fac.facility_type}</div>
                  <div>Status: {fac.operational_status}</div>
                  {fac.capacity !== null && <div>Capacity: {fac.capacity}</div>}
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {showResources &&
          layers.resources.map((res) => (
            <CircleMarker
              key={res.id}
              center={[res.latitude, res.longitude]}
              radius={6}
              pathOptions={{ color: '#eab308', fillOpacity: 0.9 }}
            >
              <Popup>
                <div className="text-xs text-slate-900">
                  <strong>{res.name}</strong>
                  <div>Available: {res.quantity_available}</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}
      </MapContainer>
    </div>
  );
}
