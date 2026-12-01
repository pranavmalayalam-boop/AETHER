import { useEffect, useState } from 'react';
import { aetherApi, extractApiError, type RiskAssessmentItem } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function RiskIntelligencePage() {
  const { selectedMissionId } = useMissionContext();
  const [risks, setRisks] = useState<RiskAssessmentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      if (!selectedMissionId) {
        setRisks([]);
        setLoading(false);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        setRisks(await aetherApi.listRiskAssessments(selectedMissionId));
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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Risk Intelligence & Prioritisation</h1>
        <p className="text-sm text-slate-400">
          Explainable multi-factor scoring engine. Priority scores indicate operational urgency and
          are NOT verified casualty counts.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState />
      ) : risks.length === 0 ? (
        <EmptyState
          title="No risk assessments available"
          description="Run the 7-agent workflow to compute sector priority scores."
        />
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">
          {risks.map((r) => (
            <Card
              key={r.id}
              title={r.zone_name}
              subtitle={`Coords: ${r.latitude.toFixed(4)}, ${r.longitude.toFixed(4)} · Confidence ${(r.confidence * 100).toFixed(0)}%`}
              actions={
                <StatusBadge
                  value={r.priority_category}
                  label={`${r.priority_category} · ${r.priority_score}/100`}
                />
              }
            >
              <div className="space-y-3 text-sm">
                <p className="text-slate-200">{r.explanation}</p>
                <p className="text-xs text-slate-400">
                  <strong className="text-slate-200">Evidence:</strong> {r.supporting_evidence}
                </p>
                <p className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
                  <strong>Recommended Action:</strong> {r.recommended_action}
                </p>
                <div className="grid grid-cols-3 gap-2 pt-1 text-xs">
                  {Object.entries(r.factor_breakdown).map(([k, v]) => (
                    <div key={k} className="rounded border border-slate-800 bg-slate-900/60 p-2">
                      <div className="truncate text-slate-400">{k.replaceAll('_', ' ')}</div>
                      <div className="font-semibold text-white">{v}</div>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
