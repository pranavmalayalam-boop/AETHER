import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { aetherApi, extractApiError, type Mission, type NavICStatus } from '../lib/api';
import { MissionContext } from './missionContextState';

export function MissionProvider({ children }: { children: ReactNode }) {
  const [missions, setMissions] = useState<Mission[]>([]);
  const [selectedMissionId, setSelectedMissionId] = useState<string>('');
  const [navicStatus, setNavicStatus] = useState<NavICStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [bannerMessage, setBannerMessage] = useState<string | null>(null);
  const [runningWorkflow, setRunningWorkflow] = useState(false);

  const fetchMissionsAndStatus = useCallback(async () => {
    const [missionList, navic] = await Promise.all([
      aetherApi.listMissions(),
      aetherApi.getNavICStatus(),
    ]);
    setMissions(missionList);
    setNavicStatus(navic);
    setSelectedMissionId((prev) => {
      if (prev && missionList.some((m) => m.id === prev)) return prev;
      return missionList[0]?.id || '';
    });
  }, []);

  const refreshContext = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await fetchMissionsAndStatus();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [fetchMissionsAndStatus]);

  useEffect(() => {
    let active = true;
    Promise.all([aetherApi.listMissions(), aetherApi.getNavICStatus()])
      .then(([missionList, navic]) => {
        if (!active) return;
        setMissions(missionList);
        setNavicStatus(navic);
        setSelectedMissionId((prev) => {
          if (prev && missionList.some((m) => m.id === prev)) return prev;
          return missionList[0]?.id || '';
        });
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
  }, []);

  const runWorkflowNow = useCallback(async () => {
    if (!selectedMissionId) return;
    setRunningWorkflow(true);
    setError(null);
    try {
      await aetherApi.runAgents(selectedMissionId);
      setBannerMessage('7-agent intelligence workflow completed and synchronized.');
      await refreshContext();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunningWorkflow(false);
    }
  }, [selectedMissionId, refreshContext]);

  const resetDemoNow = useCallback(async () => {
    setRunningWorkflow(true);
    setError(null);
    try {
      const res = await aetherApi.resetDemoMission();
      setSelectedMissionId(res.mission.id);
      setBannerMessage('DEMO FLOOD RESPONSE — INDIA mission reset cleanly.');
      await refreshContext();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setRunningWorkflow(false);
    }
  }, [refreshContext]);

  const selectedMission = missions.find((m) => m.id === selectedMissionId) || null;

  return (
    <MissionContext.Provider
      value={{
        missions,
        selectedMissionId,
        selectedMission,
        setSelectedMissionId,
        navicStatus,
        loading,
        error,
        bannerMessage,
        setBannerMessage,
        refreshContext,
        runningWorkflow,
        runWorkflowNow,
        resetDemoNow,
      }}
    >
      {children}
    </MissionContext.Provider>
  );
}
