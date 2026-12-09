import {
  AnalyticsSummary,
  AssignmentRecord,
  AuthUser,
  FloodIntelligenceResponse,
  HazardRecord,
  IncidentRecord,
  OptimizationRunResult,
  ResourceRecord,
  RouteAnalysisResult,
  StationRecord,
  UAVMissionRecord,
} from '../types/eoc';

const DEPLOYED_API_URL = 'https://resqgrid-api-jh9r.onrender.com';
const DEV_API_URL = 'http://localhost:8000';

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim();

export const API_BASE = (
  configuredApiBase || (import.meta.env.PROD ? DEPLOYED_API_URL : DEV_API_URL)
).replace(/\/+$/, '');
const TOKEN_STORAGE_KEY = 'resqgrid_jwt_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function getWebSocketUrl(): string {
  const wsBase = API_BASE.replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:');
  return `${wsBase}/ws/live`;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (!(init.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errJson = await response.json();
      detail = errJson.detail || JSON.stringify(errJson);
    } catch {
      detail = await response.text() || detail;
    }
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export const api = {
  // Health & Auth
  health: () => apiFetch<{ status: string; database: string; version: string; timestamp: string }>('/health'),
  login: (username: string, password: string) =>
    apiFetch<{ access_token: string; token_type: string; user: AuthUser }>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),
  me: () => apiFetch<AuthUser>('/api/v1/auth/me'),

  // Analytics & Audit
  analyticsSummary: () => apiFetch<AnalyticsSummary>('/api/v1/analytics/summary'),
  auditLog: (limit = 50) =>
    apiFetch<{ count: number; events: { id: number; event_type: string; entity_type: string; entity_id: string; actor_username: string; actor_role: string; summary: string; sha256_digest: string; created_at: string }[] }>(
      `/api/v1/analytics/audit?limit=${limit}`
    ),

  // Incidents
  listIncidents: (params?: { status?: string; priority?: string; category?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.priority) qs.set('priority', params.priority);
    if (params?.category) qs.set('category', params.category);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiFetch<IncidentRecord[]>(`/api/v1/incidents${suffix}`);
  },
  createIncident: (payload: Record<string, unknown>) =>
    apiFetch<IncidentRecord>('/api/v1/incidents', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateIncidentStatus: (id: string, status: string, note: string, rescued_delta = 0) =>
    apiFetch<IncidentRecord>(`/api/v1/incidents/${id}/status`, {
      method: 'POST',
      body: JSON.stringify({ status, note, rescued_delta }),
    }),
  analyzeIncidentImage: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiFetch<{ filename: string; analysis: Record<string, unknown> }>('/api/v1/incidents/analyze-image', {
      method: 'POST',
      body: fd,
    });
  },

  // Resources & Stations
  listStations: () => apiFetch<StationRecord[]>('/api/v1/stations'),
  listResources: () => apiFetch<ResourceRecord[]>('/api/v1/resources'),
  createResource: (payload: Record<string, unknown>) =>
    apiFetch<ResourceRecord>('/api/v1/resources', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateResource: (id: string, payload: Record<string, unknown>) =>
    apiFetch<ResourceRecord>(`/api/v1/resources/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  // Optimization & Assignments
  runOptimization: () =>
    apiFetch<OptimizationRunResult>('/api/v1/optimization/run', { method: 'POST' }),
  listAssignments: () => apiFetch<AssignmentRecord[]>('/api/v1/optimization/assignments'),
  proposeManualAssignment: (incident_id: string, resource_id: string, notes: string) =>
    apiFetch<AssignmentRecord>('/api/v1/optimization/assign', {
      method: 'POST',
      body: JSON.stringify({ incident_id, resource_id, notes }),
    }),
  decideAssignment: (assignmentId: string, decision: 'APPROVE' | 'REJECT', commander_notes: string) =>
    apiFetch<AssignmentRecord>(`/api/v1/optimization/assignments/${assignmentId}/decide`, {
      method: 'POST',
      body: JSON.stringify({ decision, commander_notes }),
    }),

  // GIS & Routing
  gisOverview: () =>
    apiFetch<{
      incidents: IncidentRecord[];
      resources: ResourceRecord[];
      stations: StationRecord[];
      hazards: HazardRecord[];
    }>('/api/v1/gis/overview'),
  createHazard: (payload: Record<string, unknown>) =>
    apiFetch<HazardRecord>('/api/v1/gis/hazards', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  toggleHazard: (hazardId: string) =>
    apiFetch<{ id: string; is_active: boolean }>(`/api/v1/gis/hazards/${hazardId}/toggle`, {
      method: 'PATCH',
    }),
  routeAnalysis: (payload: {
    start_lat: number;
    start_lng: number;
    dest_lat: number;
    dest_lng: number;
    vehicle_category: string;
    flood_level_override_m?: number;
  }) =>
    apiFetch<RouteAnalysisResult>('/api/v1/gis/route-analysis', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Flood & UAV
  floodReadings: () => apiFetch<FloodIntelligenceResponse>('/api/v1/flood/readings'),
  addFloodReading: (payload: Record<string, unknown>) =>
    apiFetch<unknown>('/api/v1/flood/readings', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  uavMissions: () =>
    apiFetch<{
      missions: UAVMissionRecord[];
      recent_telemetry: {
        id: number;
        drone_id: string;
        mission_id: string | null;
        lat: number;
        lng: number;
        altitude_m: number;
        speed_kmh: number;
        battery_pct: number;
        heading_deg: number;
        source_type: string;
        recorded_at: string;
      }[];
    }>('/api/v1/uav/missions'),
  createUavMission: (payload: { drone_id: string; incident_id?: string | null; altitude_m: number; sensor_mode: string; is_simulated: boolean }) =>
    apiFetch<UAVMissionRecord>('/api/v1/uav/missions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  tickUavMission: (missionId: string) =>
    apiFetch<{ mission: UAVMissionRecord }>(`/api/v1/uav/missions/${missionId}/tick`, {
      method: 'POST',
    }),
  uploadUavImage: (missionId: string, file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return apiFetch<{ mission: UAVMissionRecord; analysis: Record<string, unknown> }>(
      `/api/v1/uav/missions/${missionId}/analyze-upload`,
      { method: 'POST', body: fd }
    );
  },
};

