import { useCallback, useEffect, useState } from 'react';
import {
  aetherApi,
  extractApiError,
  type EmergencyResourceItem,
  type ResourceAssignmentItem,
} from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function ResourcePlanningPage() {
  const { selectedMissionId, selectedMission, setBannerMessage } = useMissionContext();
  const [resources, setResources] = useState<EmergencyResourceItem[]>([]);
  const [assignments, setAssignments] = useState<ResourceAssignmentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState('');
  const [resourceType, setResourceType] = useState('boat');
  const [qty, setQty] = useState('2');
  const [baseLoc, setBaseLoc] = useState('');
  const [lat, setLat] = useState('26.18');
  const [lon, setLon] = useState('91.75');

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [resList, asnList] = await Promise.all([
        aetherApi.listResources(),
        aetherApi.listAssignments(selectedMissionId || undefined),
      ]);
      setResources(resList);
      setAssignments(asnList);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedMissionId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      aetherApi.listResources(),
      aetherApi.listAssignments(selectedMissionId || undefined),
    ])
      .then(([resList, asnList]) => {
        if (!active) return;
        setResources(resList);
        setAssignments(asnList);
        setError(null);
      })
      .catch((err) => {
        if (active) setError(extractApiError(err));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedMissionId]);

  const handleAddResource = async () => {
    if (!name.trim() || !baseLoc.trim()) return;
    setError(null);
    try {
      await aetherApi.createResource({
        name,
        resource_type: resourceType,
        quantity_total: Number(qty),
        base_location_name: baseLoc,
        latitude: Number(lat),
        longitude: Number(lon),
      });
      setBannerMessage(`Registered resource "${name}".`);
      setName('');
      setBaseLoc('');
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleStatusUpdate = async (id: string, nextStatus: string) => {
    setError(null);
    try {
      await aetherApi.updateAssignmentStatus(id, nextStatus);
      setBannerMessage(`Deployment status updated to ${nextStatus}.`);
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleQuickDispatch = async (res: EmergencyResourceItem) => {
    if (!selectedMissionId || res.quantity_available < 1) return;
    setError(null);
    try {
      await aetherApi.assignResource({
        mission_id: selectedMissionId,
        resource_id: res.id,
        quantity_assigned: 1,
        target_location_name: selectedMission?.location_name || 'Mission Sector',
        target_latitude: selectedMission?.latitude ?? res.latitude,
        target_longitude: selectedMission?.longitude ?? res.longitude,
      });
      setBannerMessage(
        `Dispatched 1x ${res.name} to ${selectedMission?.location_name || 'mission'}.`,
      );
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  if (loading) return <LoadingState />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Emergency Resource Planning</h1>
        <p className="text-sm text-slate-400">
          Track rescue inventory, dispatch resources, and inspect route advisories (unverified roads
          are explicitly flagged).
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadData} />}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Register Emergency Resource">
          <div className="space-y-2.5">
            <input
              aria-label="Resource name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. NDRF Swift Boat Team B"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
            />
            <div className="grid grid-cols-2 gap-2">
              <select
                aria-label="Resource type"
                value={resourceType}
                onChange={(e) => setResourceType(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-sm text-white"
              >
                <option value="boat">Boat</option>
                <option value="rescue_team">Rescue Team</option>
                <option value="ambulance">Ambulance</option>
                <option value="fire_service">Fire Service</option>
                <option value="medical_supplies">Medical Supplies</option>
                <option value="food_water">Food & Water</option>
                <option value="rescue_equipment">Rescue Equipment</option>
              </select>
              <input
                aria-label="Quantity"
                type="number"
                min={1}
                value={qty}
                onChange={(e) => setQty(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
            </div>
            <input
              aria-label="Base location"
              value={baseLoc}
              onChange={(e) => setBaseLoc(e.target.value)}
              placeholder="Base staging location"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                aria-label="Base latitude"
                value={lat}
                onChange={(e) => setLat(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
              <input
                aria-label="Base longitude"
                value={lon}
                onChange={(e) => setLon(e.target.value)}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
              />
            </div>
            <Button
              onClick={handleAddResource}
              disabled={!name.trim() || !baseLoc.trim()}
              className="w-full"
            >
              Register Resource
            </Button>
          </div>
        </Card>

        <Card title="Resource Inventory" className="lg:col-span-2">
          {resources.length === 0 ? (
            <EmptyState title="No resources" description="Register emergency assets on the left." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-2">
                      Resource
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Type
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Avail / Total
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Status
                    </th>
                    <th scope="col" className="py-2">
                      Dispatch
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {resources.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2 pr-2">
                        <div className="font-medium text-white">{r.name}</div>
                        <div className="text-slate-400">{r.base_location_name}</div>
                      </td>
                      <td className="py-2 pr-2 uppercase text-slate-300">
                        {r.resource_type.replaceAll('_', ' ')}
                      </td>
                      <td className="py-2 pr-2 font-mono text-white">
                        {r.quantity_available} / {r.quantity_total}
                      </td>
                      <td className="py-2 pr-2">
                        <StatusBadge value={r.status} />
                      </td>
                      <td className="py-2">
                        <Button
                          variant="secondary"
                          disabled={!selectedMissionId || r.quantity_available < 1}
                          onClick={() => void handleQuickDispatch(r)}
                          className="px-2.5 py-1 text-xs"
                        >
                          Dispatch 1
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      <Card title="Mission Deployment Plan & Route Advisories">
        {assignments.length === 0 ? (
          <EmptyState
            title="No resource assignments yet"
            description="Run the 7-agent workflow or dispatch a resource above."
          />
        ) : (
          <div className="space-y-3">
            {assignments.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-900/50 p-3.5"
              >
                <div className="max-w-2xl space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-white">
                      {a.quantity_assigned}x {a.resource_name}
                    </span>
                    <StatusBadge value={a.route_status} />
                    <span className="text-xs text-slate-400">{a.distance_km} km</span>
                  </div>
                  <p className="text-xs text-slate-300">{a.rationale}</p>
                </div>
                <select
                  aria-label={`Deployment status for ${a.resource_name}`}
                  value={a.deployment_status}
                  onChange={(e) => void handleStatusUpdate(a.id, e.target.value)}
                  className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white"
                >
                  <option value="recommended">Recommended</option>
                  <option value="dispatched">Dispatched</option>
                  <option value="en_route">En Route</option>
                  <option value="on_site">On Site</option>
                  <option value="completed">Completed</option>
                  <option value="cancelled">Cancelled</option>
                </select>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
