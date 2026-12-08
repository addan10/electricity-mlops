// Types that mirror backend/app/schemas/*.py. Keep in sync.
// A later patch will generate these from the backend OpenAPI schema.

export type ModelMode = "fine_tuned" | "zero_shot";

export interface Region {
  id: string;
  name: string;
  timezone: string;
  has_data: boolean;
  has_model: boolean;
  model_version: string | null;
  model_mode: ModelMode | null;
}

export interface RegionListResponse {
  success: boolean;
  count: number;
  items: Region[];
}

export interface HistoryPoint {
  timestamp_utc: string;
  demand_mw: number;
  t2m?: number | null;
  t2mdew?: number | null;
  t2mwet?: number | null;
  qv2m?: number | null;
  rh2m?: number | null;
  prectotcorr?: number | null;
}

export interface HistoryResponse {
  success: boolean;
  region: string;
  resolution: string;
  count: number;
  start_utc: string | null;
  end_utc: string | null;
  items: HistoryPoint[];
}

export interface ForecastQuantiles {
  q10: number; q20: number; q30: number; q40: number; q50: number;
  q60: number; q70: number; q80: number; q90: number;
}

export interface ForecastPoint {
  timestamp_utc: string;
  predicted_demand_mw: number;
  quantiles?: ForecastQuantiles | null;
}

export interface ForecastResponse {
  success: boolean;
  forecast_id: string | null;
  region: string;
  horizon_hours: number;
  forecast_count: number;
  model_version: string;
  model_name: string | null;
  model_mode: ModelMode | null;
  weather_source: string;
  forecast: ForecastPoint[];
}

export interface ForecastSummary {
  id: string;
  region: string;
  horizon_hours: number;
  model_version: string;
  created_at: string;
  first_timestamp_utc: string | null;
  // Populated for admins so Reports can attribute each run to a
  // customer. Null for a normal user, whose list is already their own.
  user_id?: string | null;
  user_email?: string | null;
}

export interface ForecastListResponse {
  success: boolean;
  count: number;
  items: ForecastSummary[];
}

export interface UserPublic {
  id: string;
  email: string;
  role: "admin" | "user";
  status: "active" | "inactive" | "suspended";
  is_email_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

// POST /auth/login, /auth/register, /auth/refresh envelope.
// `access_token` is present on login + refresh; null on register + /me.
export interface AuthResponse {
  success: boolean;
  user: UserPublic;
  access_token: string | null;
  token_type: "Bearer";
  expires_in: number | null;
}

export interface SessionPublic {
  id: string;
  user_agent: string | null;
  ip: string | null;
  created_at: string;
  expires_at: string;
  current: boolean;
}

export interface SessionListResponse {
  success: boolean;
  count: number;
  items: SessionPublic[];
}

export interface GenericMessageResponse {
  success: boolean;
  message: string;
}

export interface ErrorEnvelope {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

// --- Admin ---

export interface UserListResponse {
  success: boolean;
  count: number;
  total: number;
  items: UserPublic[];
}

export interface SystemInfoResponse {
  success: boolean;
  environment: string;
  active_region: string;
  active_model: string;
  model_loaded: boolean;
  mongo_configured: boolean;
  mongo_connected: boolean;
  data_reachable: boolean;
  jwt_enabled: boolean;
}