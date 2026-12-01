import { useEffect, useState } from 'react';
import { aetherApi, extractApiError, type DetectionItem, type UploadedAsset } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function MediaAnnotationPage() {
  const { selectedMissionId } = useMissionContext();
  const [assets, setAssets] = useState<UploadedAsset[]>([]);
  const [detections, setDetections] = useState<DetectionItem[]>([]);
  const [selectedAssetId, setSelectedAssetId] = useState('');
  const [classFilter, setClassFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!selectedMissionId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const [assetList, detRes] = await Promise.all([
          aetherApi.listAssets(selectedMissionId),
          aetherApi.listDetections({ mission_id: selectedMissionId, limit: 100 }),
        ]);
        if (!active) return;
        const visualAssets = assetList.filter((a) =>
          ['uav_image', 'uav_video', 'satellite_imagery', 'historical_imagery'].includes(
            a.asset_type,
          ),
        );
        setAssets(visualAssets);
        setDetections(detRes.items);
        setSelectedAssetId((prev) =>
          prev && visualAssets.some((a) => a.id === prev) ? prev : visualAssets[0]?.id || '',
        );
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

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} />;

  const activeAsset = assets.find((a) => a.id === selectedAssetId) || null;
  const visibleDetections = detections.filter(
    (d) =>
      (!selectedAssetId || d.asset_id === selectedAssetId) &&
      (!classFilter || d.object_class === classFilter),
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Media Annotation & Frame Inspector</h1>
        <p className="text-sm text-slate-400">
          Inspect normalized bounding boxes, confidence scores, damage tags, and timestamped UAV
          video frame detections.
        </p>
      </div>

      {assets.length === 0 ? (
        <EmptyState
          title="No visual media assets in this mission"
          description="Upload UAV images, UAV videos, or satellite imagery in Data Ingestion."
        />
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Media Selector & Filter">
            <div className="space-y-3">
              <div>
                <label htmlFor="med-asset" className="mb-1 block text-xs text-slate-300">
                  Source Media
                </label>
                <select
                  id="med-asset"
                  value={selectedAssetId}
                  onChange={(e) => setSelectedAssetId(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                >
                  {assets.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.filename} ({a.asset_type})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="med-class" className="mb-1 block text-xs text-slate-300">
                  Object Class Filter
                </label>
                <select
                  id="med-class"
                  value={classFilter}
                  onChange={(e) => setClassFilter(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                >
                  <option value="">All Classes</option>
                  <option value="person">Person</option>
                  <option value="vehicle">Vehicle</option>
                  <option value="building">Building</option>
                  <option value="road">Road</option>
                  <option value="affected_region">Affected Region</option>
                </select>
              </div>

              {activeAsset && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs text-slate-300">
                  <div className="font-semibold text-white">{activeAsset.source_label}</div>
                  <div>Phase: {activeAsset.temporal_phase}</div>
                  <div>MIME: {activeAsset.mime_type}</div>
                  <div>Storage Key: {activeAsset.safe_storage_key}</div>
                </div>
              )}
            </div>
          </Card>

          <Card
            title="Bounding Box Overlay Canvas"
            subtitle={`${visibleDetections.length} detection(s) rendered`}
            className="lg:col-span-2"
          >
            <div
              className="relative aspect-video w-full overflow-hidden rounded-xl border border-slate-700 bg-slate-950"
              aria-label="Annotated media frame viewport"
            >
              {/* Grid background simulating raster/frame viewport without fabricating satellite tiles */}
              <svg viewBox="0 0 1000 562" className="h-full w-full">
                <defs>
                  <pattern id="aether-grid" width="50" height="50" patternUnits="userSpaceOnUse">
                    <path d="M 50 0 L 0 0 0 50" fill="none" stroke="#1e293b" strokeWidth="1" />
                  </pattern>
                </defs>
                <rect width="1000" height="562" fill="url(#aether-grid)" />
                <text x="20" y="30" fill="#94a3b8" fontSize="14">
                  {activeAsset
                    ? `${activeAsset.filename} (${activeAsset.temporal_phase.toUpperCase()})`
                    : 'No frame'}
                </text>
                {visibleDetections.map((d) => {
                  const x = d.bbox[0] * 1000;
                  const y = d.bbox[1] * 562;
                  const w = Math.max(24, (d.bbox[2] - d.bbox[0]) * 1000);
                  const h = Math.max(24, (d.bbox[3] - d.bbox[1]) * 562);
                  const stroke =
                    d.damage_category === 'destroyed' || d.damage_category === 'severe'
                      ? '#ef4444'
                      : '#f59e0b';
                  return (
                    <g key={d.id}>
                      <rect
                        x={x}
                        y={y}
                        width={w}
                        height={h}
                        fill="transparent"
                        stroke={stroke}
                        strokeWidth="2.5"
                      />
                      <rect x={x} y={Math.max(0, y - 20)} width={175} height={20} fill="#0f172a" />
                      <text x={x + 4} y={Math.max(14, y - 5)} fill="#f8fafc" fontSize="11">
                        {d.object_class} {(d.confidence * 100).toFixed(0)}% ({d.damage_category})
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>

            <div className="mt-4 space-y-2">
              {visibleDetections.map((d) => (
                <div
                  key={d.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2 text-xs"
                >
                  <span className="font-medium text-white">
                    {d.object_class.toUpperCase()} · {(d.confidence * 100).toFixed(1)}%
                    {d.frame_timestamp_sec !== null &&
                      ` · Frame ${d.frame_index} (${d.frame_timestamp_sec}s)`}
                  </span>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={d.damage_category} />
                    <StatusBadge value={d.is_demo ? 'demo' : d.provenance} />
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
