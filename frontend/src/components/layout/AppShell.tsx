import { useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  Bot,
  Compass,
  Crosshair,
  FileBarChart2,
  FolderKanban,
  Gauge,
  Image as ImageIcon,
  Layers,
  Menu,
  Play,
  RotateCcw,
  Satellite,
  Settings,
  ShieldAlert,
  Truck,
  UploadCloud,
  X,
} from 'lucide-react';
import { useMissionContext } from '../../context/missionContextState';
import { Button, StatusBadge, SuccessBanner } from '../ui/DesignSystem';

const NAV_ITEMS = [
  { to: '/', label: 'Command Centre', icon: Activity },
  { to: '/missions', label: 'Missions', icon: FolderKanban },
  { to: '/ingestion', label: 'Data Ingestion', icon: UploadCloud },
  { to: '/detections', label: 'Detection & Analysis', icon: Crosshair },
  { to: '/damage', label: 'Damage Assessment', icon: ShieldAlert },
  { to: '/geospatial', label: 'Geospatial Intelligence', icon: Layers },
  { to: '/navic', label: 'NavIC Positioning', icon: Satellite },
  { to: '/agents', label: 'AI Agents', icon: Bot },
  { to: '/risk', label: 'Risk Intelligence', icon: Gauge },
  { to: '/resources', label: 'Resource Planning', icon: Truck },
  { to: '/media', label: 'Media Annotation', icon: ImageIcon },
  { to: '/reports', label: 'Reports & Exports', icon: FileBarChart2 },
  { to: '/settings', label: 'System Settings', icon: Settings },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const {
    missions,
    selectedMissionId,
    selectedMission,
    setSelectedMissionId,
    navicStatus,
    bannerMessage,
    setBannerMessage,
    runningWorkflow,
    runWorkflowNow,
    resetDemoNow,
  } = useMissionContext();

  const primaryRx = navicStatus?.receivers[0];

  return (
    <div className="flex min-h-screen bg-[#060B16] text-slate-100">
      <a
        href="#aether-main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-amber-400 focus:px-4 focus:py-2 focus:font-semibold focus:text-slate-950"
      >
        Skip to main content
      </a>

      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/75 lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Responsive Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-800 bg-[#080E1C] transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-amber-500/40 bg-amber-500/15">
              <Compass className="h-5 w-5 text-amber-400" aria-hidden="true" />
            </div>
            <div>
              <span className="block text-base font-bold tracking-wider text-white">AETHER</span>
              <span className="block text-[11px] text-slate-400">Disaster Intelligence</span>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 lg:hidden"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  isActive
                    ? 'border border-amber-500/40 bg-amber-500/15 text-amber-300'
                    : 'border border-transparent text-slate-300 hover:bg-slate-800/70 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-800 px-4 py-3 text-xs text-slate-400">
          <p className="font-medium text-slate-300">NavIC / IRNSS Positioning</p>
          <p className="mt-0.5">Browser GPS disabled by policy.</p>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-[#080E1C]/95 px-4 py-3 backdrop-blur-sm lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={sidebarOpen}
              className="rounded-lg border border-slate-700 bg-slate-800 p-2 text-slate-200 lg:hidden"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>

            <div className="flex flex-wrap items-center gap-2">
              <label htmlFor="active-mission-select" className="text-xs font-medium text-slate-400">
                Mission:
              </label>
              <select
                id="active-mission-select"
                value={selectedMissionId}
                onChange={(e) => setSelectedMissionId(e.target.value)}
                className="max-w-[260px] rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm text-white focus:border-amber-400"
              >
                {missions.length === 0 && <option value="">No missions loaded</option>}
                {missions.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.title} ({m.disaster_type.toUpperCase()})
                  </option>
                ))}
              </select>
              {selectedMission?.is_demo && <StatusBadge value="demo" label="DEMO DATA" />}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <StatusBadge
              value={primaryRx ? primaryRx.status : 'disconnected'}
              label={primaryRx ? `NavIC: ${primaryRx.status}` : 'NavIC: Disconnected'}
            />
            <Button
              variant="secondary"
              onClick={resetDemoNow}
              loading={runningWorkflow}
              title="Reset reproducible India Flood demonstration dataset"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Reset Demo</span>
            </Button>
            <Button
              variant="primary"
              onClick={runWorkflowNow}
              loading={runningWorkflow}
              disabled={!selectedMissionId}
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              <span>Run 7-Agent Workflow</span>
            </Button>
          </div>
        </header>

        <main id="aether-main-content" className="flex-1 p-4 lg:p-6">
          {bannerMessage && (
            <div className="mb-4">
              <SuccessBanner message={bannerMessage} onDismiss={() => setBannerMessage(null)} />
            </div>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
