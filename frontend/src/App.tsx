import { Suspense, lazy } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { MissionProvider } from './context/MissionContext';
import { AppShell } from './components/layout/AppShell';
import { LoadingState } from './components/ui/DesignSystem';

const CommandCentrePage = lazy(() => import('./pages/CommandCentrePage'));
const MissionsPage = lazy(() => import('./pages/MissionsPage'));
const DataIngestionPage = lazy(() => import('./pages/DataIngestionPage'));
const DetectionsPage = lazy(() => import('./pages/DetectionsPage'));
const DamageAssessmentPage = lazy(() => import('./pages/DamageAssessmentPage'));
const GeospatialPage = lazy(() => import('./pages/GeospatialPage'));
const NavicPositioningPage = lazy(() => import('./pages/NavicPositioningPage'));
const AgentsPage = lazy(() => import('./pages/AgentsPage'));
const RiskIntelligencePage = lazy(() => import('./pages/RiskIntelligencePage'));
const ResourcePlanningPage = lazy(() => import('./pages/ResourcePlanningPage'));
const MediaAnnotationPage = lazy(() => import('./pages/MediaAnnotationPage'));
const ReportsExportsPage = lazy(() => import('./pages/ReportsExportsPage'));
const SystemSettingsPage = lazy(() => import('./pages/SystemSettingsPage'));

export function App() {
  return (
    <BrowserRouter>
      <MissionProvider>
        <AppShell>
          <Suspense fallback={<LoadingState message="Loading AETHER module..." />}>
            <Routes>
              <Route path="/" element={<CommandCentrePage />} />
              <Route path="/missions" element={<MissionsPage />} />
              <Route path="/ingestion" element={<DataIngestionPage />} />
              <Route path="/detections" element={<DetectionsPage />} />
              <Route path="/damage" element={<DamageAssessmentPage />} />
              <Route path="/geospatial" element={<GeospatialPage />} />
              <Route path="/navic" element={<NavicPositioningPage />} />
              <Route path="/agents" element={<AgentsPage />} />
              <Route path="/risk" element={<RiskIntelligencePage />} />
              <Route path="/resources" element={<ResourcePlanningPage />} />
              <Route path="/media" element={<MediaAnnotationPage />} />
              <Route path="/reports" element={<ReportsExportsPage />} />
              <Route path="/settings" element={<SystemSettingsPage />} />
            </Routes>
          </Suspense>
        </AppShell>
      </MissionProvider>
    </BrowserRouter>
  );
}

export default App;
