import { useEffect, useState } from 'react';
import { aetherApi, extractApiError, type GeospatialLayers } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';
import { DisasterMap } from '../components/map/DisasterMap';

export default function GeospatialPage() {
  const { selectedMissionId, selectedMission } = useMissionContext();
  const [layers, setLayers] = useState<GeospatialLayers | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [inspectedCoord, setInspectedCoord] = useState<{ lat: number; lon: number } | null>(null);

  const [toggles, setToggles] = useState({
    detections: true,
    damages: true,
    facilities: true,
    roads: true,
    riskZones: true,
    resources: true,
  });

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await aetherApi.getGeospatialLayers(selectedMissionId || undefined);
        if (active) setLayers(res);
      } catch (err) {
        if (active) setError(extractApiError(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [selectedMissionId]);

  if (loading) return <LoadingState message="Loading GIS layers..." />;
  if (error) return <ErrorBanner message={error} />;
  if (!layers) return <EmptyState title="No GIS data" description="Select a mission first." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Geospatial Intelligence</h1>
          <p className="text-sm text-slate-400">
            Multi-layer GIS view sourced strictly from NavIC records, mission assets, and imported
            layers (no browser GPS).
          </p>
        </div>
        {inspectedCoord && (
          <span className="rounded-lg border border-sky-500/40 bg-sky-500/10 px-3 py-1.5 font-mono text-xs text-sky-200">
            Selected: {inspectedCoord.lat.toFixed(5)}, {inspectedCoord.lon.toFixed(5)}
          </span>
        )}
      </div>

      <Card title="Layer Controls & Map Legend">
        <div className="flex flex-wrap gap-4 text-xs">
          {(
            [
              ['detections', 'Detections (Cyan)', layers.detections.length],
              ['damages', 'Damage Markers (Orange)', layers.damages.length],
              ['facilities', 'Critical Facilities (Green)', layers.facilities.length],
              ['roads', 'Road Network (Solid/Dashed)', layers.roads.length],
              ['riskZones', 'Priority Risk Zones', layers.risk_zones.length],
              ['resources', 'Emergency Resources (Gold)', layers.resources.length],
            ] as const
          ).map(([key, label, count]) => (
            <label
              key={key}
              className="inline-flex cursor-pointer items-center gap-2 text-slate-200"
            >
              <input
                type="checkbox"
                checked={toggles[key]}
                onChange={(e) => setToggles((prev) => ({ ...prev, [key]: e.target.checked }))}
                className="accent-amber-400"
              />
              <span>
                {label} ({count})
              </span>
            </label>
          ))}
        </div>
      </Card>

      <DisasterMap
        layers={layers}
        center={
          selectedMission?.latitude && selectedMission?.longitude
            ? [selectedMission.latitude, selectedMission.longitude]
            : [26.1855, 91.765]
        }
        heightClass="h-[480px]"
        showDetections={toggles.detections}
        showDamages={toggles.damages}
        showFacilities={toggles.facilities}
        showRoads={toggles.roads}
        showRiskZones={toggles.riskZones}
        showResources={toggles.resources}
        onSelectCoord={(lat, lon) => setInspectedCoord({ lat, lon })}
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Critical Facilities">
          {layers.facilities.length === 0 ? (
            <EmptyState title="No facilities" description="No facilities linked to this mission." />
          ) : (
            <ul className="space-y-2 text-sm">
              {layers.facilities.map((f) => (
                <li
                  key={f.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2"
                >
                  <div>
                    <div className="font-medium text-white">{f.name}</div>
                    <div className="text-xs text-slate-400">
                      {f.facility_type} · {f.latitude.toFixed(4)}, {f.longitude.toFixed(4)}
                    </div>
                  </div>
                  <StatusBadge value={f.operational_status} />
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Road Segment Accessibility">
          {layers.roads.length === 0 ? (
            <EmptyState title="No road segments" description="No road network segments imported." />
          ) : (
            <ul className="space-y-2 text-sm">
              {layers.roads.map((r) => (
                <li
                  key={r.id}
                  className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2"
                >
                  <div>
                    <div className="font-medium text-white">{r.name}</div>
                    <div className="text-xs text-slate-400">Source: {r.verified_source}</div>
                  </div>
                  <StatusBadge value={r.accessibility_status} />
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
