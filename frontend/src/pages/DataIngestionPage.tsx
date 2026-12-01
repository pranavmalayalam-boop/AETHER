import { useCallback, useEffect, useState, type DragEvent } from 'react';
import { UploadCloud } from 'lucide-react';
import { aetherApi, extractApiError, type UploadedAsset } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

const MAX_DIRECT_BYTES = 15 * 1024 * 1024;

export default function DataIngestionPage() {
  const { selectedMissionId, setBannerMessage } = useMissionContext();
  const [assets, setAssets] = useState<UploadedAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [assetType, setAssetType] = useState('uav_image');
  const [sourceLabel, setSourceLabel] = useState('Field UAV Upload');
  const [temporalPhase, setTemporalPhase] = useState('during');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  const loadAssets = useCallback(async () => {
    if (!selectedMissionId) return;
    setLoading(true);
    setError(null);
    try {
      setAssets(await aetherApi.listAssets(selectedMissionId));
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedMissionId]);

  useEffect(() => {
    if (!selectedMissionId) return;
    let active = true;
    aetherApi
      .listAssets(selectedMissionId)
      .then((res) => {
        if (!active) return;
        setAssets(res);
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

  const handleFilePick = (file: File | null) => {
    setSelectedFile(file);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (file && file.type.startsWith('image/')) {
      setPreviewUrl(URL.createObjectURL(file));
    } else {
      setPreviewUrl(null);
    }
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const dropped = e.dataTransfer.files?.[0] || null;
    handleFilePick(dropped);
  };

  const handleUpload = async () => {
    if (!selectedMissionId || !selectedFile) return;
    setUploading(true);
    setError(null);
    try {
      // Heavy videos always use direct signed object-storage registration (never buffered through serverless)
      if (assetType === 'uav_video' || selectedFile.size > MAX_DIRECT_BYTES) {
        const res = await aetherApi.createSignedUpload({
          mission_id: selectedMissionId,
          asset_type: assetType,
          source_label: sourceLabel,
          filename: selectedFile.name,
          mime_type: selectedFile.type || 'application/octet-stream',
          file_size_bytes: selectedFile.size,
          temporal_phase: temporalPhase,
        });
        setBannerMessage(
          `Registered signed object-storage upload for ${selectedFile.name} (mode: ${String(res.upload.mode)}).`,
        );
      } else {
        const form = new FormData();
        form.append('mission_id', selectedMissionId);
        form.append('asset_type', assetType);
        form.append('source_label', sourceLabel);
        form.append('temporal_phase', temporalPhase);
        form.append('file', selectedFile);
        const res = await aetherApi.uploadAssetFile(form);
        setBannerMessage(`Validated & ingested ${res.filename}.`);
      }
      handleFilePick(null);
      await loadAssets();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Multisource Data Ingestion</h1>
        <p className="text-sm text-slate-400">
          Upload satellite imagery, UAV imagery/videos, GeoJSON/CSV layers, and NavIC logs with
          strict MIME/size checks.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadAssets} />}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Ingest Dataset" subtitle="Large videos use signed object-storage URLs">
          <div className="space-y-3">
            <div>
              <label htmlFor="ing-type" className="mb-1 block text-xs font-medium text-slate-300">
                Dataset Source Type
              </label>
              <select
                id="ing-type"
                value={assetType}
                onChange={(e) => setAssetType(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
              >
                <option value="uav_image">UAV Image</option>
                <option value="uav_video">UAV Video (Signed Upload)</option>
                <option value="satellite_imagery">Satellite Imagery</option>
                <option value="historical_imagery">Historical Baseline Imagery</option>
                <option value="before_after_pair">Before / After Comparison</option>
                <option value="geojson">GeoJSON Layer</option>
                <option value="csv">CSV Dataset</option>
                <option value="navic_log">NavIC Receiver Log (NMEA / RINEX)</option>
              </select>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label
                  htmlFor="ing-phase"
                  className="mb-1 block text-xs font-medium text-slate-300"
                >
                  Temporal Phase
                </label>
                <select
                  id="ing-phase"
                  value={temporalPhase}
                  onChange={(e) => setTemporalPhase(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                >
                  <option value="before">Before Event</option>
                  <option value="during">During Event</option>
                  <option value="after">After Event</option>
                  <option value="baseline">Baseline</option>
                </select>
              </div>
              <div>
                <label htmlFor="ing-src" className="mb-1 block text-xs font-medium text-slate-300">
                  Source Label
                </label>
                <input
                  id="ing-src"
                  value={sourceLabel}
                  onChange={(e) => setSourceLabel(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
                />
              </div>
            </div>

            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              className="rounded-xl border border-dashed border-slate-700 bg-slate-900/50 p-5 text-center"
            >
              <UploadCloud className="mx-auto mb-2 h-7 w-7 text-amber-400" aria-hidden="true" />
              <p className="text-xs text-slate-300">Drag & drop a file here or browse</p>
              <label
                htmlFor="ing-file"
                className="mt-2 inline-block cursor-pointer rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-700"
              >
                Choose File
                <input
                  id="ing-file"
                  type="file"
                  className="sr-only"
                  onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
                />
              </label>
              {selectedFile && (
                <p className="mt-2 text-xs text-emerald-300">
                  Selected: {selectedFile.name} ({Math.round(selectedFile.size / 1024)} KB)
                </p>
              )}
            </div>

            {previewUrl && (
              <img
                src={previewUrl}
                alt="Preview of selected upload"
                className="max-h-40 w-full rounded-lg border border-slate-800 object-cover"
              />
            )}

            <Button
              onClick={handleUpload}
              loading={uploading}
              disabled={!selectedFile || !selectedMissionId}
              className="w-full"
            >
              Validate & Upload Dataset
            </Button>
          </div>
        </Card>

        <Card
          title="Mission Datasets"
          subtitle="Multi-source & multi-temporal inventory"
          className="lg:col-span-2"
        >
          {loading ? (
            <LoadingState />
          ) : assets.length === 0 ? (
            <EmptyState
              title="No assets ingested yet"
              description="Upload UAV imagery, satellite rasters, GeoJSON, or NavIC logs."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 text-xs uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-3">
                      Filename / Source
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Type
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Phase
                    </th>
                    <th scope="col" className="py-2 pr-3">
                      Size
                    </th>
                    <th scope="col" className="py-2">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {assets.map((a) => (
                    <tr key={a.id}>
                      <td className="py-2.5 pr-3">
                        <div className="font-medium text-white">{a.filename}</div>
                        <div className="text-xs text-slate-400">{a.source_label}</div>
                      </td>
                      <td className="py-2.5 pr-3 text-xs text-slate-300">{a.asset_type}</td>
                      <td className="py-2.5 pr-3 text-xs uppercase text-slate-300">
                        {a.temporal_phase}
                      </td>
                      <td className="py-2.5 pr-3 text-xs text-slate-400">
                        {(a.file_size_bytes / 1024).toFixed(1)} KB
                      </td>
                      <td className="py-2.5">
                        <StatusBadge value={a.is_demo ? 'demo' : a.validation_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
