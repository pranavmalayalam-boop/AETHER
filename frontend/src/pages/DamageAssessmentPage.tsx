import { useEffect, useState } from 'react';
import { aetherApi, extractApiError, type DamageAssessmentItem } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function DamageAssessmentPage() {
  const { selectedMissionId } = useMissionContext();
  const [items, setItems] = useState<DamageAssessmentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await aetherApi.listDamageAssessments(selectedMissionId || undefined);
        if (!active) return;
        setItems(res);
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
  }, [selectedMissionId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Damage Assessment</h1>
        <p className="text-sm text-slate-400">
          Multi-temporal infrastructure damage classification. Visual estimations are explicitly
          separated from verified field inspections.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState
          title="No damage assessments recorded"
          description="Run the 7-agent workflow to evaluate damage from mission detections."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {items.map((item) => (
            <Card
              key={item.id}
              title={`${item.target_type.replaceAll('_', ' ').toUpperCase()} Assessment`}
              subtitle={new Date(item.assessed_at).toLocaleString()}
              actions={
                <div className="flex items-center gap-2">
                  <StatusBadge value={item.severity} />
                  <StatusBadge value={item.verification_status} />
                </div>
              }
            >
              <div className="space-y-2 text-sm text-slate-300">
                <p>
                  <strong className="text-slate-100">Evidence:</strong> {item.evidence_summary}
                </p>
                <p>
                  <strong className="text-slate-100">Explanation:</strong> {item.explanation}
                </p>
                <div className="flex flex-wrap gap-4 pt-2 text-xs text-slate-400">
                  <span>Confidence: {(item.confidence * 100).toFixed(1)}%</span>
                  <span>
                    Location:{' '}
                    {item.latitude !== null && item.longitude !== null
                      ? `${item.latitude.toFixed(4)}, ${item.longitude.toFixed(4)}`
                      : 'Unavailable'}
                  </span>
                  {item.before_asset_id && item.after_asset_id && (
                    <span className="text-sky-300">
                      Before/After Pair: {item.before_asset_id} vs {item.after_asset_id}
                    </span>
                  )}
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
