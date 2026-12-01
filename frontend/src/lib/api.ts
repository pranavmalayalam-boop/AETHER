import axios from 'axios';
import { env } from './env';

export const apiClient = axios.create({
  baseURL: env.VITE_API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface HealthStatus {
  status: string;
  service: string;
  environment: string;
}

export async function fetchBackendHealth(): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>('/api/health');
  return data;
}
