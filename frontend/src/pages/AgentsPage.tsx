import { useEffect, useState } from 'react';
import { Bot } from 'lucide-react';
import { aetherApi, extractApiError, type AgentExecutionItem } from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';

export default function AgentsPage() {
  const { selectedMissionId, runningWorkflow, runWorkflowNow } = useMissionContext();
  const [executions, setExecutions] = useState<AgentExecutionItem[]>([]);
  const [jobs, setJobs] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [ex, jb] = await Promise.all([
          aetherApi.listAgentExecutions(selectedMissionId || undefined),
          aetherApi.listProcessingJobs(selectedMissionId || undefined),
        ]);
        if (!active) return;
        setExecutions(ex);
        setJobs(jb);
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
  }, [selectedMissionId, runningWorkflow]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">AI Agents Orchestration</h1>
          <p className="text-sm text-slate-400">
            Seven cooperating specialised agents exchanging structured inputs, evidence references,
            and validated outputs.
          </p>
        </div>
        <Button onClick={runWorkflowNow} loading={runningWorkflow} disabled={!selectedMissionId}>
          Execute 7-Agent Pipeline
        </Button>
      </div>

      {error && <ErrorBanner message={error} />}

      {loading ? (
        <LoadingState />
      ) : executions.length === 0 ? (
        <EmptyState
          title="No agent executions recorded"
          description="Click Execute 7-Agent Pipeline to run all seven agents on the active mission."
        />
      ) : (
        <div className="space-y-4">
          {executions.slice(0, 14).map((agt) => (
            <Card
              key={agt.id}
              title={`Step ${agt.step_order}: ${agt.agent_name}`}
              subtitle={`Mode: ${agt.execution_mode} · Confidence: ${(agt.confidence * 100).toFixed(0)}%`}
              actions={<StatusBadge value={agt.status} />}
            >
              <div className="grid gap-4 text-xs md:grid-cols-3">
                <div>
                  <div className="mb-1 flex items-center gap-1.5 font-semibold text-slate-300">
                    <Bot className="h-3.5 w-3.5 text-sky-400" aria-hidden="true" />
                    <span>Dependencies</span>
                  </div>
                  <p className="text-slate-400">
                    {agt.depends_on.length > 0 ? agt.depends_on.join(', ') : 'Root stage (none)'}
                  </p>
                </div>
                <div>
                  <div className="mb-1 font-semibold text-slate-300">Input Summary</div>
                  <pre className="overflow-x-auto rounded bg-slate-950 p-2 text-slate-300">
                    {JSON.stringify(agt.input_summary, null, 2)}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 font-semibold text-slate-300">Structured Output</div>
                  <pre className="overflow-x-auto rounded bg-slate-950 p-2 text-emerald-200">
                    {JSON.stringify(agt.output_summary, null, 2)}
                  </pre>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      {jobs.length > 0 && (
        <Card title="Background Processing Jobs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 uppercase text-slate-400">
                <tr>
                  <th scope="col" className="py-2 pr-3">
                    Job ID
                  </th>
                  <th scope="col" className="py-2 pr-3">
                    Type
                  </th>
                  <th scope="col" className="py-2 pr-3">
                    Stage
                  </th>
                  <th scope="col" className="py-2 pr-3">
                    Progress
                  </th>
                  <th scope="col" className="py-2">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {jobs.map((j) => (
                  <tr key={String(j.id)}>
                    <td className="py-2 pr-3 font-mono text-slate-300">{String(j.id)}</td>
                    <td className="py-2 pr-3 text-white">{String(j.job_type)}</td>
                    <td className="py-2 pr-3 text-slate-300">{String(j.current_stage)}</td>
                    <td className="py-2 pr-3 text-slate-200">{String(j.progress_pct)}%</td>
                    <td className="py-2">
                      <StatusBadge value={String(j.status)} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
