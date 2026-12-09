export type UserRole =
  | 'SYSTEM_ADMIN'
  | 'INCIDENT_COMMANDER'
  | 'OPERATIONS_OFFICER'
  | 'FIELD_RESPONDER'
  | 'MEDICAL_OFFICER'
  | 'OBSERVER';

export interface AuthUser {
  id: string;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  badge_id?: string | null;
  is_active: boolean;
}

export type IncidentStatus =
  | 'REPORTED'
  | 'VERIFIED'
  | 'PRIORITIZED'
  | 'ASSIGNED'
  | 'DISPATCHED'
  | 'EN_ROUTE'
  | 'ON_SCENE'
  | 'RESOLVED'
  | 'CLOSED';

export interface IncidentHistoryItem {
  id: number;
  from_status: string | null;
  to_status: string;
  actor_name: string;
  note: string;
  created_at: string;
}

export interface AssignmentRecord {
  id: string;
  incident_id: string;
  resource_id: string;
  resource_name?: string | null;
  resource_category?: string | null;
  status: 'PROPOSED' | 'APPROVED' | 'REJECTED' | 'ACTIVE' | 'RELEASED' | 'CANCELLED';
  cost_score: number;
  distance_km: number;
  estimated_eta_mins: number;
  selection_reasons: string[];
  proposed_by: string;
  approved_by_name?: string | null;
  commander_notes?: string | null;
  audit_signature?: string | null;
  created_at: string;
  approved_at?: string | null;
  released_at?: string | null;
}

export interface IncidentRecord {
  id: string;
  title: string;
  category: string;
  description: string;
  lat: number;
  lng: number;
  address: string;
  sector: string;
  severity: number;
  vulnerability_score: number;
  escalation_factor: number;
  risk_score: number;
  urgency_score: number;
  priority: 'P1_CRITICAL' | 'P2_HIGH' | 'P3_MODERATE' | 'P4_LOW';
  status: IncidentStatus;
  affected_persons: number;
  injured_persons: number;
  trapped_persons: number;
  rescued_persons: number;
  environmental_conditions: Record<string, number | string>;
  required_resource_types: string[];
  triage_reasons: string[];
  recommended_actions: string[];
  image_url?: string | null;
  is_simulated: boolean;
  created_at: string;
  updated_at: string;
  history: IncidentHistoryItem[];
  assignments: AssignmentRecord[];
}

export interface StationRecord {
  id: string;
  name: string;
  station_type: string;
  lat: number;
  lng: number;
  address: string;
  sector: string;
  contact_channel: string;
  is_operational: boolean;
}

export interface ResourceRecord {
  id: string;
  name: string;
  category: string;
  station_id: string;
  station_name?: string | null;
  lat: number;
  lng: number;
  crew_size: number;
  rescue_capacity: number;
  speed_kmh: number;
  equipment: string[];
  equipment_condition: 'OPTIMAL' | 'GOOD' | 'DEGRADED' | 'OUT_OF_SERVICE';
  equipment_readiness_pct: number;
  fuel_battery_pct: number;
  status: 'AVAILABLE' | 'ASSIGNED' | 'DISPATCHED' | 'EN_ROUTE' | 'ON_SCENE' | 'MAINTENANCE';
  maintenance_status: 'NONE' | 'SCHEDULED' | 'IN_MAINTENANCE';
  current_incident_id?: string | null;
  updated_at: string;
}

export interface HazardRecord {
  id: string;
  name: string;
  hazard_type: string;
  coordinates: [number, number][];
  risk_level: 'impassable' | 'caution';
  severity: number;
  data_source: string;
  is_active: boolean;
}

export interface RouteAnalysisResult {
  route_mode?: 'GROUND' | 'WATER_SIMULATED' | 'AERIAL_SIMULATED';
  route_status: string;
  primary_blocked: boolean;
  waypoints: [number, number][];
  road_segments: { from: string; to: string; road: string; distance_km: number; elevated: boolean }[];
  route_segments?: { from: string; to: string; label: string; distance_km: number; mode: string; elevated?: boolean }[];
  blocked_segments: { road: string; from: string; to: string; reasons: string[] }[];
  caution_notes?: string[];
  safe_distance_km: number;
  safe_eta_mins: number | null;
  algorithm: string;
  data_provenance: string[];
  safety_verified: boolean;
  safety_disclaimer: string;
}

export interface OptimizationRunResult {
  algorithm: string;
  summary: string;
  available_pool_count: number;
  recommended_assignments: {
    assignment_id: string;
    incident_id: string;
    incident_title: string;
    incident_priority: string;
    resource_id: string;
    resource_name: string;
    resource_category: string;
    cost_score: number;
    distance_km: number;
    estimated_eta_mins: number;
    selection_reasons: string[];
    status: string;
  }[];
  unassigned_incidents: {
    incident_id: string;
    title: string;
    priority: string;
    reason: string;
  }[];
}

export interface AnalyticsSummary {
  kpis: {
    total_incidents: number;
    active_incidents: number;
    critical_incidents: number;
    trapped_persons: number;
    confirmed_extractions: number;
    available_units: number;
    dispatched_units: number;
    maintenance_units: number;
    total_units: number;
    pending_approvals: number;
    active_assignments: number;
  };
  priority_distribution: Record<string, number>;
  category_distribution: Record<string, number>;
  status_distribution: Record<string, number>;
  recent_timeline: {
    id: number;
    incident_id: string;
    from_status: string | null;
    to_status: string;
    actor_name: string;
    note: string;
    created_at: string;
  }[];
}

export interface FloodReadingRecord {
  id: number;
  station_name: string;
  sector: string;
  lat: number;
  lng: number;
  water_level_m: number;
  rainfall_mm_hr: number;
  warning_threshold_m: number;
  danger_threshold_m: number;
  road_cutoff_threshold_m: number;
  source_type: 'HISTORICAL' | 'LIVE_SENSOR' | 'SIMULATED';
  notes?: string | null;
  recorded_at: string;
}

export interface FloodIntelligenceResponse {
  historical: FloodReadingRecord[];
  live_sensor: FloodReadingRecord[];
  simulated: FloodReadingRecord[];
  forecasts_by_station: Record<
    string,
    {
      trend_m_per_hr: number;
      current_level_m: number;
      danger_threshold_m: number;
      road_cutoff_threshold_m: number;
      road_inundated: boolean;
      source_types_used: string[];
      method: string;
      predictions: {
        hours_ahead: number;
        timestamp: string;
        predicted_water_level_m: number;
        exceeds_danger: boolean;
        exceeds_road_cutoff: boolean;
        source_type: string;
      }[];
    }
  >;
}

export interface UAVMissionRecord {
  id: string;
  drone_id: string;
  incident_id?: string | null;
  mission_status: string;
  lat: number;
  lng: number;
  altitude_m: number;
  battery_pct: number;
  progress_pct: number;
  sensor_mode: string;
  is_simulated: boolean;
  detection_results: Record<string, unknown>;
  uploaded_image_path?: string | null;
  started_at: string;
  updated_at: string;
}

