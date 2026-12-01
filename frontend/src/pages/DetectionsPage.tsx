import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { aetherApi, extractApiError, type DetectionItem } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function DetectionsPage() {
  const { selectedMissionId } = useMissionContext();
  const [items, setItems] = useState<DetectionItem[]>([]);
  const [total, setTotal] = useState(0);
  const [objectClass, setObjectClass] = useState('');
  const [minConfidence, setMinConfidence] = useState(0.5);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const limit = 20;

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await aetherApi.listDetections({
          mission_id: selectedMissionId || undefined,
          object_class: objectClass || undefined,
          min_confidence: minConfidence,
          limit,
          offset,
        });
        if (!active) return;
        setItems(res.items);
        setTotal(res.total);
      } catch (err) {
        if (!active) return;
        setError(extractApiError(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [selectedMissionId, objectClass, minConfidence, offset]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Detection & Analysis</h1>
          <p className="text-sm text-slate-400">
            Filterable object detections with provenance tags (model inference vs demo sample).
          </p>
        </div>
        <Link to="/media" className="text-sm font-medium text-amber-400 hover:underline">
          Inspect Bounding Boxes in Media Annotation
        </Link>
      </div>

      <Card title="Filters" subtitle={`Showing ${items.length} of ${total} detections`}>
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label htmlFor="det-class" className="mb-1 block text-xs font-medium text-slate-300">
              Object Class
            </label>
            <select
              id="det-class"
              value={objectClass}
              onChange={(e) => {
                setOffset(0);
                setObjectClass(e.target.value);
              }}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            >
              <option value="">All Classes</option>
              <option value="person">Person</option>
              <option value="vehicle">Vehicle</option>
              <option value="building">Building</option>
              <option value="road">Road</option>
              <option value="affected_region">Affected Region</option>
            </select>
          </div>
          <div>
            <label htmlFor="det-conf" className="mb-1 block text-xs font-medium text-slate-300">
              Min Confidence: {(minConfidence * 100).toFixed(0)}%
            </label>
            <input
              id="det-conf"
              type="range"
              min={0}
              max={0.95}
              step={0.05}
              value={minConfidence}
              onChange={(e) => {
                setOffset(0);
                setMinConfidence(Number(e.target.value));
              }}
              className="w-48 accent-amber-400"
            />
          </div>
        </div>
      </Card>

      {error && <ErrorBanner message={error} />}

      <Card title="Detection Records">
        {loading ? (
          <LoadingState />
        ) : items.length === 0 ? (
          <EmptyState
            title="No matching detections"
            description="Adjust filters or run the 7-agent workflow."
          />
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-3">
                      Class
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Confidence
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Damage
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Coordinates
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Provenance
                    </th>
                    <th scope="col" className="py-2">
                      Model / Source
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {items.map((d) => (
                    <tr key={d.id}>
                      <td className="py-2.5 pr-3 font-medium uppercase text-white">
                        {d.object_class}
                      </td>
                      <td className="py-2.5 pr-3 text-slate-200">
                        {(d.confidence * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={d.damage_category} />
                      </td>
                      <td className="py-2.5 pr-3 font-mono text-xs text-slate-300">
                        {d.latitude !== null && d.longitude !== null
                          ? `${d.latitude.toFixed(4)}, ${d.longitude.toFixed(4)}`
                          : 'Unavailable'}
                      </td>
                      <td className="py-2.5 pr-3">
                        <StatusBadge value={d.is_demo ? 'demo' : d.provenance} />
                      </td>
                      <td className="py-2.5 text-xs text-slate-400">
                        {d.model_name}
                        {d.frame_timestamp_sec !== null && ` (t=${d.frame_timestamp_sec}s)`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between">
              <Button
                variant="secondary"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - limit))}
              >
                Previous
              </Button>
              <span className="text-xs text-slate-400">
                Page {Math.floor(offset / limit) + 1} of {Math.max(1, Math.ceil(total / limit))}
              </span>
              <Button
                variant="secondary"
                disabled={offset + limit >= total}
                onClick={() => setOffset(offset + limit)}
              >
                Next
              </Button>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
