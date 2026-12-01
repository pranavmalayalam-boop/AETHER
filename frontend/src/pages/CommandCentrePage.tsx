import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Bot,
  Building2,
  Car,
  Clock,
  Satellite,
  ShieldAlert,
  Truck,
  Users,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import {
  aetherApi,
  extractApiError,
  type DashboardSummary,
  type GeospatialLayers,
} from '../lib/api';
import { useMissionContext } from '../context/missionContextState';
import {
  Card,
  EmptyState,
  ErrorBanner,
  LoadingState,
  StatusBadge,
} from '../components/ui/DesignSystem';
import { DisasterMap } from '../components/map/DisasterMap';

export default function CommandCentrePage() {
  const { selectedMissionId, selectedMission } = useMissionContext();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [layers, setLayers] = useState<GeospatialLayers | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [sum, geo] = await Promise.all([
          aetherApi.getDashboardSummary(selectedMissionId || undefined),
          aetherApi.getGeospatialLayers(selectedMissionId || undefined),
        ]);
        if (!active) return;
        setSummary(sum);
        setLayers(geo);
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

  if (loading) return <LoadingState message="Synchronizing Command Centre intelligence..." />;
  if (error) return <ErrorBanner message={error} />;
  if (!summary) {
    return (
      <EmptyState
        title="No mission telemetry available"
        description="Create or reset the India Flood demo mission to populate Command Centre metrics."
      />
    );
  }

  const detectionChartData = Object.entries(summary.detection_breakdown).map(([name, count]) => ({
    name: name.replaceAll('_', ' '),
    count,
  }));
  const damageChartData = Object.entries(summary.damage_breakdown).map(([severity, count]) => ({
    severity,
    count,
  }));

  const kpis = [
    {
      label: 'Active Missions',
      value: summary.active_missions,
      icon: Activity,
      tone: 'text-sky-400',
    },
    {
      label: 'Total Detections',
      value: summary.total_detections,
      icon: ShieldAlert,
      tone: 'text-amber-400',
    },
    {
      label: 'Detected People (Visual)',
      value: summary.detected_people,
      icon: Users,
      tone: 'text-cyan-300',
    },
    {
      label: 'Detected Vehicles',
      value: summary.detected_vehicles,
      icon: Car,
      tone: 'text-indigo-300',
    },
    {
      label: 'Identified Buildings',
      value: summary.identified_buildings,
      icon: Building2,
      tone: 'text-slate-200',
    },
    {
      label: 'Damaged Infrastructure',
      value: summary.damaged_infrastructure,
      icon: ShieldAlert,
      tone: 'text-rose-400',
    },
    {
      label: 'Critical Locations',
      value: summary.critical_locations,
      icon: ShieldAlert,
      tone: 'text-rose-400',
    },
    {
      label: 'Available Resources',
      value: summary.available_resources,
      icon: Truck,
      tone: 'text-emerald-400',
    },
    { label: 'Pending Jobs', value: summary.pending_jobs, icon: Clock, tone: 'text-amber-300' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Command Centre</h1>
          <p className="text-sm text-slate-400">
            From Satellite Intelligence to Coordinated Emergency Response.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {selectedMission?.is_demo && <StatusBadge value="demo" label="DEMONSTRATION MISSION" />}
          <StatusBadge
            value={summary.navic_status.primary_status}
            label={`NavIC Records: ${summary.navic_status.records_count}`}
          />
          <span className="text-xs text-slate-400">
            Last analysis:{' '}
            {summary.last_analysis_update
              ? new Date(summary.last_analysis_update).toLocaleString()
              : 'Not run yet'}
          </span>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        {kpis.map(({ label, value, icon: Icon, tone }) => (
          <div key={label} className="rounded-xl border border-slate-800 bg-[#0C1322] p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>{label}</span>
              <Icon className={`h-4 w-4 ${tone}`} aria-hidden="true" />
            </div>
            <p className="mt-2 text-2xl font-bold text-white">{value}</p>
          </div>
        ))}
      </div>

      {/* Map + Priority Zones */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card
          title="Geographic Overview"
          subtitle="NavIC-referenced detections, facilities, and priority sectors"
          className="lg:col-span-2"
          actions={
            <Link to="/geospatial" className="text-xs font-medium text-amber-400 hover:underline">
              Open Full GIS View
            </Link>
          }
        >
          {layers ? (
            <DisasterMap
              layers={layers}
              center={
                selectedMission?.latitude && selectedMission?.longitude
                  ? [selectedMission.latitude, selectedMission.longitude]
                  : [26.1855, 91.765]
              }
              heightClass="h-[340px]"
            />
          ) : (
            <EmptyState title="No layers" description="Select a mission to inspect GIS layers." />
          )}
        </Card>

        <Card
          title="Priority Locations & Alerts"
          subtitle="Explainable risk scores (never casualty counts)"
          actions={
            <Link to="/risk" className="text-xs font-medium text-amber-400 hover:underline">
              Risk Engine
            </Link>
          }
        >
          {summary.priority_zones.length === 0 ? (
            <EmptyState
              title="No priority zones scored"
              description="Run the 7-agent workflow to compute risk priorities."
            />
          ) : (
            <ul className="space-y-3">
              {summary.priority_zones.map((zone) => (
                <li
                  key={zone.id}
                  className="rounded-lg border border-slate-800 bg-slate-900/60 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-white">{zone.zone_name}</span>
                    <StatusBadge
                      value={zone.priority_category}
                      label={`${zone.priority_category} (${zone.priority_score})`}
                    />
                  </div>
                  <p className="mt-1.5 text-xs text-slate-300">{zone.recommended_action}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Charts + Agent Activity */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Detection Statistics" subtitle="Stored detections by object class">
          {detectionChartData.length === 0 ? (
            <EmptyState title="No detections" description="Ingest media or run agents." />
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={detectionChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      color: '#f8fafc',
                    }}
                  />
                  <Bar dataKey="count" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card title="Damage Severity Distribution" subtitle="Preliminary visual estimations">
          {damageChartData.length === 0 ? (
            <EmptyState
              title="No damage assessments"
              description="Assessments appear here after analysis."
            />
          ) : (
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={damageChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="severity" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      color: '#f8fafc',
                    }}
                  />
                  <Bar dataKey="count" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        <Card
          title="Recent AI Agent Activity"
          subtitle="7-agent workflow telemetry"
          actions={
            <Link to="/agents" className="text-xs font-medium text-amber-400 hover:underline">
              Inspect Agents
            </Link>
          }
        >
          {summary.recent_agent_activity.length === 0 ? (
            <EmptyState title="No agent runs" description="Trigger the workflow in the header." />
          ) : (
            <ul className="space-y-2.5">
              {summary.recent_agent_activity.map((agt) => (
                <li
                  key={agt.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/50 px-3 py-2"
                >
                  <div className="flex items-center gap-2">
                    <Bot className="h-4 w-4 text-sky-400" aria-hidden="true" />
                    <span className="text-xs font-medium text-slate-200">{agt.agent_name}</span>
                  </div>
                  <StatusBadge value={agt.status} />
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex items-center gap-2 border-t border-slate-800 pt-3 text-xs text-slate-400">
            <Satellite className="h-4 w-4 text-amber-400" aria-hidden="true" />
            <span>
              NavIC Hardware Ports: {summary.navic_status.hardware_ports_detected} |{' '}
              <Link to="/navic" className="text-amber-400 hover:underline">
                Manage Receiver Logs
              </Link>
            </span>
          </div>
        </Card>
      </div>
    </div>
  );
}
