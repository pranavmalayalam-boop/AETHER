import { useCallback, useEffect, useState } from 'react';
import { ExternalLink, Satellite } from 'lucide-react';
import {
  aetherApi,
  extractApiError,
  type GeoreferenceItem,
  type NavICAccuracyReport,
  type NavICRecord,
  type NavICStatus,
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

export default function NavicPositioningPage() {
  const { selectedMissionId, setBannerMessage, refreshContext } = useMissionContext();
  const [status, setStatus] = useState<NavICStatus | null>(null);
  const [records, setRecords] = useState<NavICRecord[]>([]);
  const [georefs, setGeorefs] = useState<GeoreferenceItem[]>([]);
  const [accuracy, setAccuracy] = useState<NavICAccuracyReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [nmeaText, setNmeaText] = useState('');
  const [rinexText, setRinexText] = useState('');
  const [rinexKind, setRinexKind] = useState<'observation' | 'navigation'>('observation');
  const [manualLat, setManualLat] = useState('');
  const [manualLon, setManualLon] = useState('');
  const [manualAlt, setManualAlt] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [st, recs, geos, acc] = await Promise.all([
        aetherApi.getNavICStatus(),
        aetherApi.listNavICRecords(selectedMissionId || undefined),
        aetherApi.listGeoreferences(selectedMissionId || undefined),
        selectedMissionId ? aetherApi.getNavICAccuracy(selectedMissionId) : Promise.resolve(null),
      ]);
      setStatus(st);
      setRecords(recs);
      setGeorefs(geos);
      setAccuracy(acc);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedMissionId]);

  useEffect(() => {
    let active = true;
    Promise.all([
      aetherApi.getNavICStatus(),
      aetherApi.listNavICRecords(selectedMissionId || undefined),
      aetherApi.listGeoreferences(selectedMissionId || undefined),
      selectedMissionId ? aetherApi.getNavICAccuracy(selectedMissionId) : Promise.resolve(null),
    ])
      .then(([st, recs, geos, acc]) => {
        if (!active) return;
        setStatus(st);
        setRecords(recs);
        setGeorefs(geos);
        setAccuracy(acc);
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

  const handleImportNmea = async () => {
    if (!selectedMissionId || !nmeaText.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await aetherApi.importNavICNmea({
        mission_id: selectedMissionId,
        content: nmeaText,
      });
      setBannerMessage(
        `Imported ${String(res.imported_count)} NavIC fix(es); rejected ${String(res.rejected_non_navic)} non-NavIC GPS sentences.`,
      );
      setNmeaText('');
      await loadData();
      await refreshContext();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleImportRinex = async () => {
    if (!selectedMissionId || !rinexText.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await aetherApi.importNavICRinex({
        mission_id: selectedMissionId,
        content: rinexText,
        file_kind: rinexKind,
      });
      setBannerMessage(
        `Parsed RINEX ${rinexKind} log (${String(res.imported_count || 0)} position record(s) extracted).`,
      );
      setRinexText('');
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleManualEntry = async () => {
    if (!selectedMissionId || !manualLat || !manualLon) return;
    setSubmitting(true);
    setError(null);
    try {
      await aetherApi.recordManualCoordinate({
        mission_id: selectedMissionId,
        latitude: Number(manualLat),
        longitude: Number(manualLon),
        altitude_m: manualAlt ? Number(manualAlt) : null,
        note: 'Operator manual fallback coordinate',
      });
      setBannerMessage('Recorded manual coordinate clearly labelled MANUAL (non-NavIC).');
      setManualLat('');
      setManualLon('');
      setManualAlt('');
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading NavIC telemetry & georeferencing..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">NavIC Positioning & Georeferencing</h1>
          <p className="text-sm text-slate-400">
            ISRO Navigation with Indian Constellation (NavIC / IRNSS). Browser GPS and silent GPS
            substitution are disabled.
          </p>
        </div>
        {status && (
          <a
            href={status.reference_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-amber-300 hover:bg-slate-800"
          >
            <Satellite className="h-3.5 w-3.5" aria-hidden="true" />
            <span>ISRO NavIC Reference</span>
            <ExternalLink className="h-3 w-3" aria-hidden="true" />
          </a>
        )}
      </div>

      {error && <ErrorBanner message={error} onRetry={loadData} />}

      {/* Accuracy Evaluation */}
      {accuracy && (
        <Card
          title="Positional Accuracy Evaluation (Target: Mean Error <= 10 m)"
          subtitle="Evaluated strictly against independent surveyed reference coordinates"
          actions={
            <StatusBadge
              value={accuracy.evaluated ? (accuracy.meets_target ? 'ok' : 'high') : 'unknown'}
              label={
                accuracy.evaluated
                  ? accuracy.meets_target
                    ? 'WITHIN 10m TARGET'
                    : 'EXCEEDS 10m TARGET'
                  : 'NOT EVALUATED'
              }
            />
          }
        >
          <p className="text-sm font-medium text-white">{accuracy.message}</p>
          <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-xs text-slate-400">Observations</div>
              <div className="mt-1 text-lg font-bold text-white">
                {accuracy.evaluated_observations}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-xs text-slate-400">Mean Error</div>
              <div className="mt-1 text-lg font-bold text-white">
                {accuracy.mean_positional_error_m !== null
                  ? `${accuracy.mean_positional_error_m} m`
                  : '—'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-xs text-slate-400">RMSE</div>
              <div className="mt-1 text-lg font-bold text-white">
                {accuracy.rmse_m !== null ? `${accuracy.rmse_m} m` : '—'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
              <div className="text-xs text-slate-400">Max Error</div>
              <div className="mt-1 text-lg font-bold text-white">
                {accuracy.max_positional_error_m !== null
                  ? `${accuracy.max_positional_error_m} m`
                  : '—'}
              </div>
            </div>
          </div>
          <p className="mt-3 text-xs text-slate-400">{accuracy.methodology}</p>
        </Card>
      )}

      {/* Import Forms */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card
          title="Import NavIC NMEA 0183 Log"
          subtitle="Accepts GI talker & NMEA 4.11 sysID=4; rejects $GP"
        >
          <div className="space-y-3">
            <label htmlFor="nmea-input" className="sr-only">
              NMEA 0183 sentences
            </label>
            <textarea
              id="nmea-input"
              rows={4}
              value={nmeaText}
              onChange={(e) => setNmeaText(e.target.value)}
              placeholder="$GIGGA,053015.00,2611.1300,N,09144.7480,E,1,06,0.9,145.0,M,0.0,M,,*..."
              className="w-full rounded-lg border border-slate-700 bg-slate-900 p-2.5 font-mono text-xs text-white"
            />
            <Button
              onClick={handleImportNmea}
              loading={submitting}
              disabled={!nmeaText.trim()}
              className="w-full"
            >
              Import NMEA Log
            </Button>
          </div>
        </Card>

        <Card
          title="Import RINEX Log (Obs / Nav)"
          subtitle="Supports constellation code 'I' (IRNSS/NavIC)"
        >
          <div className="space-y-3">
            <select
              aria-label="RINEX file kind"
              value={rinexKind}
              onChange={(e) => setRinexKind(e.target.value as 'observation' | 'navigation')}
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
            >
              <option value="observation">RINEX Observation</option>
              <option value="navigation">RINEX Navigation</option>
            </select>
            <textarea
              aria-label="RINEX content"
              rows={3}
              value={rinexText}
              onChange={(e) => setRinexText(e.target.value)}
              placeholder="Paste RINEX v3.xx header & 'I' records..."
              className="w-full rounded-lg border border-slate-700 bg-slate-900 p-2.5 font-mono text-xs text-white"
            />
            <Button
              onClick={handleImportRinex}
              loading={submitting}
              disabled={!rinexText.trim()}
              className="w-full"
            >
              Import RINEX Log
            </Button>
          </div>
        </Card>

        <Card
          title="Manual Coordinate Fallback"
          subtitle="Explicitly labelled MANUAL (never NavIC-derived)"
        >
          <div className="space-y-2.5">
            <input
              aria-label="Manual latitude"
              value={manualLat}
              onChange={(e) => setManualLat(e.target.value)}
              placeholder="Latitude (-90 to 90)"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
            />
            <input
              aria-label="Manual longitude"
              value={manualLon}
              onChange={(e) => setManualLon(e.target.value)}
              placeholder="Longitude (-180 to 180)"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
            />
            <input
              aria-label="Manual altitude"
              value={manualAlt}
              onChange={(e) => setManualAlt(e.target.value)}
              placeholder="Altitude meters (optional)"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white"
            />
            <Button
              variant="secondary"
              onClick={handleManualEntry}
              loading={submitting}
              disabled={!manualLat || !manualLon}
              className="w-full"
            >
              Save Manual Coordinate
            </Button>
          </div>
        </Card>
      </div>

      {/* Stored Records & Georeferences */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="NavIC & Coordinate Records">
          {records.length === 0 ? (
            <EmptyState
              title="No positioning records"
              description="Import NMEA/RINEX or add manual coordinates."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-2">
                      System
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Lat / Lon
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Sats / HDOP
                    </th>
                    <th scope="col" className="py-2">
                      Provenance
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {records.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2 pr-2 text-white">
                        {r.navigation_system}
                        <div className="text-slate-400">
                          {r.talker_id} · {r.sentence_type}
                        </div>
                      </td>
                      <td className="py-2 pr-2 font-mono text-slate-200">
                        {r.latitude.toFixed(5)}, {r.longitude.toFixed(5)}
                      </td>
                      <td className="py-2 pr-2 text-slate-300">
                        {r.satellites_used ?? '—'} / {r.hdop ?? '—'}
                      </td>
                      <td className="py-2">
                        <StatusBadge value={r.provenance} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card title="Image-to-Ground Georeferencing Log">
          {georefs.length === 0 ? (
            <EmptyState
              title="No georeference records"
              description="Run the 7-agent pipeline to georeference assets."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 uppercase text-slate-400">
                  <tr>
                    <th scope="col" className="py-2 pr-2">
                      Method
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Coordinates
                    </th>
                    <th scope="col" className="py-2 pr-2">
                      Metadata
                    </th>
                    <th scope="col" className="py-2">
                      Error
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {georefs.map((g) => (
                    <tr key={g.id}>
                      <td className="py-2 pr-2 text-white">
                        {g.georeferencing_method}
                        <div className="text-slate-400">GSD: {g.gsd_m_per_px ?? '—'} m/px</div>
                      </td>
                      <td className="py-2 pr-2 font-mono text-slate-200">
                        {g.latitude !== null && g.longitude !== null
                          ? `${g.latitude.toFixed(5)}, ${g.longitude.toFixed(5)}`
                          : 'Unavailable'}
                      </td>
                      <td className="py-2 pr-2">
                        <StatusBadge value={g.coordinate_source} />
                      </td>
                      <td className="py-2 text-slate-200">
                        {g.positional_error_m !== null
                          ? `${g.positional_error_m} m`
                          : 'Unreferenced'}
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
