import { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { aetherApi, extractApiError, type MissionReport } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

function triggerDownload(filename: string, content: string, mimeType: string) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function ReportsExportsPage() {
  const { selectedMissionId, setBannerMessage } = useMissionContext();
  const [report, setReport] = useState<MissionReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!selectedMissionId) {
        setReport(null);
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        setReport(await aetherApi.getMissionReport(selectedMissionId));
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

  const handleDownloadCsv = async () => {
    if (!selectedMissionId) return;
    try {
      const csv = await aetherApi.getCsvExportUrl(selectedMissionId);
      triggerDownload(`aether_${selectedMissionId}_detections.csv`, csv, 'text/csv;charset=utf-8');
      setBannerMessage('Downloaded detections CSV export.');
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleDownloadGeoJson = async () => {
    if (!selectedMissionId) return;
    try {
      const geo = await aetherApi.getGeoJsonExport(selectedMissionId);
      triggerDownload(
        `aether_${selectedMissionId}_detections.geojson`,
        JSON.stringify(geo, null, 2),
        'application/geo+json;charset=utf-8',
      );
      setBannerMessage('Downloaded validated RFC 7946 GeoJSON FeatureCollection.');
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleDownloadReport = () => {
    if (!report) return;
    triggerDownload(
      `aether_${report.mission_id}_report.md`,
      report.markdown,
      'text/markdown;charset=utf-8',
    );
    setBannerMessage('Downloaded Markdown Mission Intelligence Report.');
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} />;
  if (!report) {
    return (
      <EmptyState title="No report available" description="Select a mission to generate exports." />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Reports & Exports</h1>
          <p className="text-sm text-slate-400">
            Download validated CSV tables, RFC 7946 GeoJSON FeatureCollections, and complete Mission
            Reports.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={handleDownloadCsv}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Export CSV</span>
          </Button>
          <Button variant="secondary" onClick={handleDownloadGeoJson}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Export GeoJSON</span>
          </Button>
          <Button variant="primary" onClick={handleDownloadReport}>
            <Download className="h-4 w-4" aria-hidden="true" />
            <span>Download Report (.md)</span>
          </Button>
        </div>
      </div>

      <Card
        title={report.mission_title}
        subtitle={`Sources: ${report.data_sources_count} · Jobs: ${report.processing_jobs_count}`}
        actions={report.is_demo ? <StatusBadge value="demo" label="DEMO REPORT" /> : undefined}
      >
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">
              NavIC Accuracy Summary
            </h3>
            <p className="text-sm text-slate-200">{report.navic_positioning.accuracy.message}</p>
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">
              Explicit Limitations
            </h3>
            <ul className="list-disc space-y-1 pl-4 text-xs text-slate-300">
              {report.limitations.map((lim, i) => (
                <li key={i}>{lim}</li>
              ))}
            </ul>
          </div>
        </div>
        <pre className="mt-4 max-h-96 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-4 text-xs text-slate-200">
          {report.markdown}
        </pre>
      </Card>
    </div>
  );
}
