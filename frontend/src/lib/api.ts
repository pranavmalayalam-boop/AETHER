import axios from 'axios';
import { env } from './env';

export const apiClient = axios.create({
  baseURL: env.VITE_API_BASE_URL,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const OPERATOR_KEY_STORAGE = 'aether_operator_api_key';

export function getOperatorApiKey(): string {
  try {
    return sessionStorage.getItem(OPERATOR_KEY_STORAGE) || '';
  } catch {
    return '';
  }
}

export function setOperatorApiKey(key: string): void {
  try {
    if (key.trim()) {
      sessionStorage.setItem(OPERATOR_KEY_STORAGE, key.trim());
    } else {
      sessionStorage.removeItem(OPERATOR_KEY_STORAGE);
    }
  } catch {
    // Ignore storage unavailability in restricted contexts
  }
}

apiClient.interceptors.request.use((config) => {
  const key = getOperatorApiKey();
  if (key) {
    config.headers['X-AETHER-API-Key'] = key;
  }
  return config;
});

export function extractApiError(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: string } | undefined)?.detail;
    if (detail) return detail;
    if (err.message) return err.message;
  }
  if (err instanceof Error) return err.message;
  return 'An unexpected request error occurred.';
}

export interface Mission {
  id: string;
  code: string;
  title: string;
  disaster_type: 'flood' | 'earthquake' | 'cyclone' | 'landslide' | 'wildfire' | 'other';
  description: string;
  location_name: string;
  latitude: number | null;
  longitude: number | null;
  coordinate_source: string;
  priority: 'critical' | 'high' | 'medium' | 'low';
  status: 'active' | 'monitoring' | 'resolved' | 'archived';
  started_at: string;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface DashboardSummary {
  active_missions: number;
  total_detections: number;
  detected_people: number;
  detected_vehicles: number;
  identified_buildings: number;
  damaged_infrastructure: number;
  critical_locations: number;
  available_resources: number;
  pending_jobs: number;
  navic_status: {
    receivers_count: number;
    records_count: number;
    primary_status: string;
    hardware_ports_detected: number;
  };
  last_analysis_update: string | null;
  detection_breakdown: Record<string, number>;
  damage_breakdown: Record<string, number>;
  priority_zones: Array<{
    id: string;
    zone_name: string;
    priority_score: number;
    priority_category: string;
    latitude: number;
    longitude: number;
    recommended_action: string;
    is_demo: boolean;
  }>;
  recent_agent_activity: Array<{
    id: string;
    agent_name: string;
    status: string;
    confidence: number;
    completed_at: string | null;
  }>;
}

export interface UploadedAsset {
  id: string;
  mission_id: string;
  asset_type: string;
  source_label: string;
  filename: string;
  safe_storage_key: string;
  mime_type: string;
  file_size_bytes: number;
  temporal_phase: string;
  acquired_at: string | null;
  validation_status: string;
  metadata: Record<string, unknown>;
  is_demo: boolean;
  created_at: string;
}

export interface DetectionItem {
  id: string;
  mission_id: string;
  asset_id: string | null;
  georeference_id: string | null;
  object_class: string;
  confidence: number;
  bbox: [number, number, number, number];
  frame_index: number | null;
  frame_timestamp_sec: number | null;
  latitude: number | null;
  longitude: number | null;
  damage_category: string;
  provenance: string;
  model_name: string;
  detected_at: string;
  is_demo: boolean;
}

export interface DamageAssessmentItem {
  id: string;
  mission_id: string;
  asset_id: string | null;
  detection_id: string | null;
  target_type: string;
  severity: string;
  confidence: number;
  latitude: number | null;
  longitude: number | null;
  evidence_summary: string;
  explanation: string;
  verification_status: string;
  before_asset_id: string | null;
  after_asset_id: string | null;
  assessed_at: string;
  is_demo: boolean;
}

export interface NavICStatus {
  designated_constellation: string;
  reference_url: string;
  browser_geolocation_enabled: boolean;
  hardware_serial_ports: Array<{ device: string; description: string; hwid: string }>;
  receivers: Array<{
    id: string;
    receiver_code: string;
    model: string;
    navigation_system: string;
    connection_mode: string;
    status: string;
    last_seen_at: string | null;
    is_demo: boolean;
  }>;
}

export interface NavICRecord {
  id: string;
  mission_id: string;
  navigation_system: string;
  talker_id: string;
  sentence_type: string;
  latitude: number;
  longitude: number;
  altitude_m: number | null;
  recorded_at: string;
  fix_status: string;
  satellites_used: number | null;
  hdop: number | null;
  position_uncertainty_m: number | null;
  crs: string;
  provenance: string;
  import_method: string;
  validation_status: string;
  is_demo: boolean;
}

export interface NavICAccuracyReport {
  evaluated: boolean;
  message: string;
  evaluated_observations: number;
  mean_positional_error_m: number | null;
  max_positional_error_m: number | null;
  rmse_m: number | null;
  target_threshold_m: number;
  meets_target: boolean | null;
  isro_reference_url: string;
  methodology: string;
}

export interface GeoreferenceItem {
  id: string;
  mission_id: string;
  asset_id: string | null;
  navic_record_id: string | null;
  latitude: number | null;
  longitude: number | null;
  altitude_m: number | null;
  gsd_m_per_px: number | null;
  coordinate_source: string;
  georeferencing_method: string;
  position_uncertainty_m: number | null;
  metadata_completeness: string;
  positional_error_m: number | null;
  timestamp: string;
  is_demo: boolean;
}

export interface GeospatialLayers {
  detections: Array<{
    id: string;
    object_class: string;
    confidence: number;
    damage_category: string;
    latitude: number;
    longitude: number;
    provenance: string;
    is_demo: boolean;
  }>;
  damages: Array<{
    id: string;
    target_type: string;
    severity: string;
    latitude: number;
    longitude: number;
    verification_status: string;
    is_demo: boolean;
  }>;
  facilities: Array<{
    id: string;
    name: string;
    facility_type: string;
    latitude: number;
    longitude: number;
    operational_status: string;
    capacity: number | null;
  }>;
  roads: Array<{
    id: string;
    name: string;
    start_lat: number;
    start_lon: number;
    end_lat: number;
    end_lon: number;
    accessibility_status: string;
    verified_source: string;
  }>;
  risk_zones: Array<{
    id: string;
    zone_name: string;
    priority_score: number;
    priority_category: string;
    latitude: number;
    longitude: number;
    recommended_action: string;
  }>;
  resources: Array<{
    id: string;
    name: string;
    resource_type: string;
    quantity_available: number;
    latitude: number;
    longitude: number;
  }>;
}

export interface AgentExecutionItem {
  id: string;
  mission_id: string;
  job_id: string | null;
  agent_name: string;
  step_order: number;
  depends_on: string[];
  status: string;
  execution_mode: string;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  evidence_refs: string[];
  confidence: number;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface RiskAssessmentItem {
  id: string;
  mission_id: string;
  zone_name: string;
  latitude: number;
  longitude: number;
  priority_score: number;
  priority_category: string;
  factor_breakdown: Record<string, number>;
  supporting_evidence: string;
  explanation: string;
  recommended_action: string;
  confidence: number;
  assessed_at: string;
  is_demo: boolean;
}

export interface EmergencyResourceItem {
  id: string;
  name: string;
  resource_type: string;
  quantity_total: number;
  quantity_available: number;
  base_location_name: string;
  latitude: number;
  longitude: number;
  status: string;
  is_demo: boolean;
}

export interface ResourceAssignmentItem {
  id: string;
  mission_id: string;
  resource_id: string;
  resource_name: string;
  resource_type: string;
  quantity_assigned: number;
  target_location_name: string;
  target_latitude: number;
  target_longitude: number;
  distance_km: number;
  route_status: string;
  rationale: string;
  deployment_status: string;
  assigned_at: string;
  is_demo: boolean;
}

export interface MissionReport {
  mission_id: string;
  mission_title: string;
  is_demo: boolean;
  data_sources_count: number;
  processing_jobs_count: number;
  detection_statistics: Record<string, number>;
  damage_findings: Record<string, number>;
  priority_areas: Array<{
    zone_name: string;
    priority_score: number;
    priority_category: string;
    recommended_action: string;
  }>;
  resource_recommendations: Array<{
    target: string;
    quantity: number;
    distance_km: number;
    route_status: string;
    rationale: string;
  }>;
  geospatial_findings: { facilities_count: number; road_segments_count: number };
  navic_positioning: { records_count: number; accuracy: NavICAccuracyReport };
  limitations: string[];
  recommendations: string[];
  markdown: string;
}

export const aetherApi = {
  async getDashboardSummary(missionId?: string): Promise<DashboardSummary> {
    const { data } = await apiClient.get<DashboardSummary>('/api/dashboard/summary', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async listMissions(): Promise<Mission[]> {
    const { data } = await apiClient.get<Mission[]>('/api/missions');
    return data;
  },
  async createMission(payload: Partial<Mission>): Promise<Mission> {
    const { data } = await apiClient.post<Mission>('/api/missions', payload);
    return data;
  },
  async updateMission(id: string, payload: Partial<Mission>): Promise<Mission> {
    const { data } = await apiClient.patch<Mission>(`/api/missions/${id}`, payload);
    return data;
  },
  async resetDemoMission(): Promise<{ reset: boolean; mission: Mission }> {
    const { data } = await apiClient.post<{ reset: boolean; mission: Mission }>(
      '/api/missions/demo/reset',
    );
    return data;
  },
  async listAssets(missionId?: string): Promise<UploadedAsset[]> {
    const { data } = await apiClient.get<UploadedAsset[]>('/api/assets', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async uploadAssetFile(formData: FormData): Promise<{ asset_id: string; filename: string }> {
    const { data } = await apiClient.post('/api/assets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  async createSignedUpload(
    payload: Record<string, unknown>,
  ): Promise<{ asset_id: string; upload: Record<string, unknown> }> {
    const { data } = await apiClient.post('/api/assets/signed-upload', payload);
    return data;
  },
  async listDetections(
    params: Record<string, unknown>,
  ): Promise<{ total: number; items: DetectionItem[] }> {
    const { data } = await apiClient.get('/api/detections', { params });
    return data;
  },
  async listDamageAssessments(missionId?: string): Promise<DamageAssessmentItem[]> {
    const { data } = await apiClient.get<DamageAssessmentItem[]>('/api/damage-assessments', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async createDamageAssessment(payload: Record<string, unknown>): Promise<{ id: string }> {
    const { data } = await apiClient.post('/api/damage-assessments', payload);
    return data;
  },
  async getNavICStatus(): Promise<NavICStatus> {
    const { data } = await apiClient.get<NavICStatus>('/api/navic/status');
    return data;
  },
  async listNavICRecords(missionId?: string): Promise<NavICRecord[]> {
    const { data } = await apiClient.get<NavICRecord[]>('/api/navic/records', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async importNavICNmea(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    const { data } = await apiClient.post('/api/navic/import-nmea', payload);
    return data;
  },
  async importNavICRinex(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    const { data } = await apiClient.post('/api/navic/import-rinex', payload);
    return data;
  },
  async recordManualCoordinate(payload: Record<string, unknown>): Promise<Record<string, unknown>> {
    const { data } = await apiClient.post('/api/navic/manual', payload);
    return data;
  },
  async getNavICAccuracy(missionId: string): Promise<NavICAccuracyReport> {
    const { data } = await apiClient.get<NavICAccuracyReport>(`/api/navic/accuracy/${missionId}`);
    return data;
  },
  async listGeoreferences(missionId?: string): Promise<GeoreferenceItem[]> {
    const { data } = await apiClient.get<GeoreferenceItem[]>('/api/georeference', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async projectGeoreference(payload: Record<string, unknown>): Promise<GeoreferenceItem> {
    const { data } = await apiClient.post<GeoreferenceItem>('/api/georeference/project', payload);
    return data;
  },
  async getGeospatialLayers(missionId?: string): Promise<GeospatialLayers> {
    const { data } = await apiClient.get<GeospatialLayers>('/api/geospatial/layers', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async runAgents(
    missionId: string,
  ): Promise<{ job_id: string; status: string; summary: Record<string, unknown> }> {
    const { data } = await apiClient.post(`/api/agents/run/${missionId}`);
    return data;
  },
  async listAgentExecutions(missionId?: string): Promise<AgentExecutionItem[]> {
    const { data } = await apiClient.get<AgentExecutionItem[]>('/api/agents/executions', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async listProcessingJobs(missionId?: string): Promise<Array<Record<string, unknown>>> {
    const { data } = await apiClient.get('/api/jobs', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async listRiskAssessments(missionId: string): Promise<RiskAssessmentItem[]> {
    const { data } = await apiClient.get<RiskAssessmentItem[]>(`/api/risk/${missionId}`);
    return data;
  },
  async listResources(): Promise<EmergencyResourceItem[]> {
    const { data } = await apiClient.get<EmergencyResourceItem[]>('/api/resources');
    return data;
  },
  async createResource(payload: Record<string, unknown>): Promise<{ id: string }> {
    const { data } = await apiClient.post('/api/resources', payload);
    return data;
  },
  async listAssignments(missionId?: string): Promise<ResourceAssignmentItem[]> {
    const { data } = await apiClient.get<ResourceAssignmentItem[]>('/api/resources/assignments', {
      params: missionId ? { mission_id: missionId } : undefined,
    });
    return data;
  },
  async assignResource(payload: Record<string, unknown>): Promise<{ id: string }> {
    const { data } = await apiClient.post('/api/resources/assignments', payload);
    return data;
  },
  async updateAssignmentStatus(id: string, deployment_status: string): Promise<{ id: string }> {
    const { data } = await apiClient.patch(`/api/resources/assignments/${id}`, {
      deployment_status,
    });
    return data;
  },
  async getMissionReport(missionId: string): Promise<MissionReport> {
    const { data } = await apiClient.get<MissionReport>(`/api/exports/${missionId}/report`);
    return data;
  },
  async getCsvExportUrl(missionId: string): Promise<string> {
    const { data } = await apiClient.get<string>(`/api/exports/${missionId}/csv`, {
      responseType: 'text',
    });
    return data;
  },
  async getGeoJsonExport(missionId: string): Promise<Record<string, unknown>> {
    const { data } = await apiClient.get<Record<string, unknown>>(
      `/api/exports/${missionId}/geojson`,
    );
    return data;
  },
  async getSystemStatus(): Promise<Record<string, unknown>> {
    const { data } = await apiClient.get('/api/system/status');
    return data;
  },
  async getAuditLogs(): Promise<Array<Record<string, unknown>>> {
    const { data } = await apiClient.get('/api/system/audit-logs');
    return data;
  },
  async getIsroOverview(): Promise<{
    disclaimer: string;
    navic_reference_url: string;
    integrations: Array<{ name: string; role: string }>;
  }> {
    const { data } = await apiClient.get('/api/system/isro-overview');
    return data;
  },
};
