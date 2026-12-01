import { useEffect, useState } from 'react';
import { ExternalLink, KeyRound, Satellite } from 'lucide-react';
import { aetherApi, extractApiError, getOperatorApiKey, setOperatorApiKey } from '../lib/api';
import {
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function SystemSettingsPage() {
  const [sysStatus, setSysStatus] = useState<Record<string, unknown> | null>(null);
  const [isro, setIsro] = useState<{
    disclaimer: string;
    navic_reference_url: string;
    integrations: Array<{ name: string; role: string }>;
  } | null>(null);
  const [audits, setAudits] = useState<Array<Record<string, unknown>>>([]);
  const [apiKeyInput, setApiKeyInput] = useState(getOperatorApiKey());
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [st, isroData, logData] = await Promise.all([
          aetherApi.getSystemStatus(),
          aetherApi.getIsroOverview(),
          aetherApi.getAuditLogs(),
        ]);
        if (!active) return;
        setSysStatus(st);
        setIsro(isroData);
        setAudits(logData);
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
  }, []);

  const handleSaveKey = () => {
    setOperatorApiKey(apiKeyInput);
    setSavedNotice('Operator session API key updated in sessionStorage (never persisted in repo).');
  };

  if (loading) return <LoadingState />;
  if (error) return <ErrorBanner message={error} />;

  const dbObj = (sysStatus?.database || {}) as Record<string, unknown>;
  const redisObj = (sysStatus?.redis_queue || {}) as Record<string, unknown>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">
          System Settings & Space Technology Alignment
        </h1>
        <p className="text-sm text-slate-400">
          Infrastructure connectivity, security session settings, audit log, and ISRO DMS / Earth
          Observation context.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Platform Infrastructure Health">
          <dl className="space-y-2.5 text-sm">
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono text-white">
                {String(sysStatus?.environment || 'unknown')}
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Database ({String(dbObj.dialect || '—')})</dt>
              <dd>
                <StatusBadge
                  value={dbObj.connected ? 'ok' : 'error'}
                  label={dbObj.connected ? 'CONNECTED' : 'ERROR'}
                />
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Redis / RQ Worker Queue</dt>
              <dd>
                <StatusBadge
                  value={redisObj.connected ? 'ok' : 'unknown'}
                  label={redisObj.connected ? 'CONNECTED' : 'LOCAL SYNC FALLBACK'}
                />
              </dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-400">Supabase Object Storage</dt>
              <dd>
                <StatusBadge
                  value={sysStatus?.storage_configured ? 'ok' : 'unknown'}
                  label={sysStatus?.storage_configured ? 'CONFIGURED' : 'UNCONFIGURED'}
                />
              </dd>
            </div>
          </dl>
        </Card>

        <Card
          title="Operator Session Key (Optional)"
          subtitle="Stored only in browser sessionStorage when API key auth is enabled"
        >
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-amber-400" aria-hidden="true" />
              <label htmlFor="op-key" className="text-xs text-slate-300">
                X-AETHER-API-Key
              </label>
            </div>
            <input
              id="op-key"
              type="password"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder="Leave blank in open local-dev mode"
              className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-white"
            />
            <Button variant="secondary" onClick={handleSaveKey}>
              Save Session Key
            </Button>
            {savedNotice && <p className="text-xs text-emerald-300">{savedNotice}</p>}
          </div>
        </Card>
      </div>

      {isro && (
        <Card
          title="ISRO Space Technology & Disaster Management Connection"
          subtitle="Complementary satellite + UAV + NavIC observation architecture"
          actions={
            <a
              href={isro.navic_reference_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 text-xs text-amber-300 hover:underline"
            >
              <Satellite className="h-3.5 w-3.5" aria-hidden="true" />
              <span>ISRO NavIC Official Info</span>
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          }
        >
          <p className="mb-4 rounded-lg border border-sky-500/30 bg-sky-500/10 p-3 text-xs text-sky-200">
            {isro.disclaimer}
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            {isro.integrations.map((item) => (
              <div
                key={item.name}
                className="rounded-lg border border-slate-800 bg-slate-900/50 p-3"
              >
                <h3 className="text-sm font-semibold text-white">{item.name}</h3>
                <p className="mt-1 text-xs text-slate-300">{item.role}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card title="Security & Operational Audit Log">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 uppercase text-slate-400">
              <tr>
                <th scope="col" className="py-2 pr-3">
                  Timestamp
                </th>
                <th scope="col" className="py-2 pr-3">
                  Actor
                </th>
                <th scope="col" className="py-2 pr-3">
                  Action
                </th>
                <th scope="col" className="py-2">
                  Detail
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {audits.slice(0, 20).map((a) => (
                <tr key={String(a.id)}>
                  <td className="py-2 pr-3 text-slate-400">
                    {new Date(String(a.created_at)).toLocaleString()}
                  </td>
                  <td className="py-2 pr-3 font-mono text-slate-200">{String(a.actor)}</td>
                  <td className="py-2 pr-3 text-amber-300">{String(a.action)}</td>
                  <td className="py-2 text-slate-300">{String(a.detail)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
