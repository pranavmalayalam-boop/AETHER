import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Activity, Radio, ShieldAlert } from 'lucide-react';
import { env } from './lib/env';

function OverviewPage() {
  return (
    <main className="mx-auto max-w-5xl px-6 py-12">
      <header className="mb-8 flex items-center justify-between border-b border-slate-800 pb-6">
        <div className="flex items-center gap-3">
          <ShieldAlert className="h-8 w-8 text-amber-400" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-white">{env.VITE_APP_NAME}</h1>
            <p className="text-sm text-slate-400">
              Disaster Intelligence & NavIC Telemetry Platform
            </p>
          </div>
        </div>
        <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
          {env.VITE_APP_ENV}
        </span>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-2 flex items-center gap-2 text-sky-400">
            <Radio className="h-5 w-5" />
            <h2 className="font-semibold text-white">NavIC Receiver Pipeline</h2>
          </div>
          <p className="text-sm text-slate-400">
            Ready for NMEA 0183, IRNSS/NavIC receiver frames, and RINEX observation/navigation
            streams.
          </p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="mb-2 flex items-center gap-2 text-amber-400">
            <Activity className="h-5 w-5" />
            <h2 className="font-semibold text-white">AI & Geospatial Workers</h2>
          </div>
          <p className="text-sm text-slate-400">
            Heavy computer vision and raster processing run in dedicated background workers outside
            Vercel serverless.
          </p>
        </div>
      </section>
    </main>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<OverviewPage />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
