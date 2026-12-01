import { createContext, useContext } from 'react';
import type { Mission, NavICStatus } from '../lib/api';

export interface MissionContextValue {
  missions: Mission[];
  selectedMissionId: string;
  selectedMission: Mission | null;
  setSelectedMissionId: (id: string) => void;
  navicStatus: NavICStatus | null;
  loading: boolean;
  error: string | null;
  bannerMessage: string | null;
  setBannerMessage: (msg: string | null) => void;
  refreshContext: () => Promise<void>;
  runningWorkflow: boolean;
  runWorkflowNow: () => Promise<void>;
  resetDemoNow: () => Promise<void>;
}

export const MissionContext = createContext<MissionContextValue | undefined>(undefined);

export function useMissionContext(): MissionContextValue {
  const ctx = useContext(MissionContext);
  if (!ctx) {
    throw new Error('useMissionContext must be used inside MissionProvider');
  }
  return ctx;
}
