// Typed fetch client for the FastAPI backend.
// Always sends cookies (credentials: "include") so the auth session works.

import type {
  AuthResponse,
  ErrorEnvelope,
  ForecastListResponse,
  ForecastResponse,
  GenericMessageResponse,
  HistoryResponse,
  Region,
  RegionListResponse,
  SessionListResponse,
  SystemInfoResponse,
  UserListResponse,
  UserPublic,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details?: Record<string, unknown> | null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

// Access tokens live for 15 minutes; when a request comes back 401 we
// silently try the refresh cookie once and replay the original call.
// A single in-flight refresh is shared so a page that fans out several
// parallel requests never triggers more than one refresh round-trip.
let refreshInFlight: Promise<boolean> | null = null;

async function tryRefresh(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const r = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        cache: "no-store",
        headers: { "Content-Type": "application/json" },
      });
      return r.ok;
    } catch {
      return false;
    } finally {
      // Clear the slot after a microtask so parallel callers of this
      // promise still see the same resolved value.
      setTimeout(() => {
        refreshInFlight = null;
      }, 0);
    }
  })();
  return refreshInFlight;
}

async function doFetch(path: string, init: RequestInit): Promise<Response> {
  return fetch(`${API_BASE}${path}`, {
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
    ...init,
  });
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  { _retry = false }: { _retry?: boolean } = {},
): Promise<T> {
  let res: Response;
  try {
    res = await doFetch(path, init);
  } catch (networkError) {
    throw new ApiError(
      0,
      "network_error",
      networkError instanceof Error
        ? networkError.message
        : "Network request failed.",
    );
  }

  // Auto-refresh on expired access token. Never try on the refresh or
  // login routes themselves — a 401 there is the real answer.
  if (
    res.status === 401 &&
    !_retry &&
    !path.startsWith("/auth/refresh") &&
    !path.startsWith("/auth/login")
  ) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      return request<T>(path, init, { _retry: true });
    }
  }

  if (!res.ok) {
    let body: ErrorEnvelope | null = null;
    try {
      body = (await res.json()) as ErrorEnvelope;
    } catch {
      body = null;
    }
    throw new ApiError(
      res.status,
      body?.code ?? "unknown",
      body?.message ?? res.statusText,
      body?.details ?? null,
    );
  }

  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string, init?: RequestInit) => request<T>(path, init),
  post: <T>(path: string, body?: unknown, init?: RequestInit) =>
    request<T>(path, {
      method: "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
      ...init,
    }),
  patch: <T>(path: string, body?: unknown, init?: RequestInit) =>
    request<T>(path, {
      method: "PATCH",
      body: body === undefined ? undefined : JSON.stringify(body),
      ...init,
    }),
  delete: <T>(path: string, init?: RequestInit) =>
    request<T>(path, { method: "DELETE", ...init }),
};

// --- public region / forecast / auth ---

export const listRegions = () => api.get<RegionListResponse>("/regions");

export const getRegion = (id: string) => api.get<Region>(`/regions/${id}`);

export const getRegionHistory = (
  id: string,
  params: {
    start?: string;
    end?: string;
    resolution?: "hour" | "day";
    limit?: number;
  } = {},
) => {
  const qs = new URLSearchParams();
  if (params.start) qs.set("start", params.start);
  if (params.end) qs.set("end", params.end);
  if (params.resolution) qs.set("resolution", params.resolution);
  if (params.limit) qs.set("limit", String(params.limit));
  const query = qs.toString();
  return api.get<HistoryResponse>(
    `/regions/${id}/history${query ? `?${query}` : ""}`,
  );
};

export const runForecast = (opts: { region?: string; horizon?: number } = {}) => {
  const qs = new URLSearchParams();
  if (opts.region) qs.set("region", opts.region);
  if (opts.horizon) qs.set("horizon", String(opts.horizon));
  const query = qs.toString();
  return api.get<ForecastResponse>(`/forecast${query ? `?${query}` : ""}`);
};

export const listForecasts = (
  opts: { region?: string; limit?: number } = {},
) => {
  const qs = new URLSearchParams();
  if (opts.region) qs.set("region", opts.region);
  if (opts.limit) qs.set("limit", String(opts.limit));
  const query = qs.toString();
  return api.get<ForecastListResponse>(
    `/forecasts${query ? `?${query}` : ""}`,
  );
};

export const getForecastById = (forecastId: string) =>
  api.get<ForecastResponse>(`/forecasts/${forecastId}`);

export async function downloadForecastExport(
  forecastId: string,
  fmt: "xlsx" | "csv",
  filename: string,
): Promise<void> {
  const res = await fetch(
    `${API_BASE}/forecasts/${forecastId}/export?fmt=${fmt}`,
    { credentials: "include", cache: "no-store" },
  );
  if (!res.ok) {
    let body: ErrorEnvelope | null = null;
    try {
      body = (await res.json()) as ErrorEnvelope;
    } catch {
      body = null;
    }
    throw new ApiError(
      res.status,
      body?.code ?? "export_failed",
      body?.message ?? res.statusText,
      body?.details ?? null,
    );
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export const authMe = () => api.get<UserPublic>("/auth/me");

export const authLogin = (email: string, password: string) =>
  api.post<AuthResponse>("/auth/login", { email, password });

export const authRegister = (email: string, password: string) =>
  api.post<AuthResponse>("/auth/register", { email, password });

export const authLogout = () =>
  api.post<{ success: boolean }>("/auth/logout");

// --- change password + session management ---

export const authChangePassword = (
  current_password: string,
  new_password: string,
) =>
  api.post<GenericMessageResponse>("/auth/change-password", {
    current_password,
    new_password,
  });

export const authListSessions = () =>
  api.get<SessionListResponse>("/auth/sessions");

export const authRevokeSession = (sessionId: string) =>
  api.delete<GenericMessageResponse>(`/auth/sessions/${sessionId}`);

export const authLogoutAll = () =>
  api.post<GenericMessageResponse>("/auth/logout-all");

// --- forgot / reset password ---

export const authForgotPassword = (email: string) =>
  api.post<GenericMessageResponse>("/auth/forgot-password", { email });

export const authResetPassword = (token: string, new_password: string) =>
  api.post<GenericMessageResponse>("/auth/reset-password", {
    token,
    new_password,
  });

// --- email verification ---

export const authSendVerification = () =>
  api.post<GenericMessageResponse>("/auth/send-verification");

export const authVerifyEmail = (token: string) =>
  api.post<GenericMessageResponse>("/auth/verify-email", { token });

// --- admin ---

export const adminListUsers = (params: { limit?: number; offset?: number } = {}) => {
  const qs = new URLSearchParams();
  if (params.limit) qs.set("limit", String(params.limit));
  if (params.offset) qs.set("offset", String(params.offset));
  const query = qs.toString();
  return api.get<UserListResponse>(`/admin/users${query ? `?${query}` : ""}`);
};

export const adminSetUserStatus = (
  userId: string,
  status: "active" | "inactive",
) => api.patch<UserPublic>(`/admin/users/${userId}/status`, { status });

export const adminSetUserRole = (
  userId: string,
  role: "admin" | "user",
) => api.patch<UserPublic>(`/admin/users/${userId}/role`, { role });

// Hard-delete a user. Backend cascades their sessions, reset + verification
// tokens; forecasts stay but are detached (user_id -> NULL).
export const adminDeleteUser = async (userId: string): Promise<void> => {
  const res = await fetch(`${API_BASE}/admin/users/${userId}`, {
    method: "DELETE",
    credentials: "include",
    cache: "no-store",
  });
  if (!res.ok && res.status !== 204) {
    let body: ErrorEnvelope | null = null;
    try {
      body = (await res.json()) as ErrorEnvelope;
    } catch {
      body = null;
    }
    throw new ApiError(
      res.status,
      body?.code ?? "delete_failed",
      body?.message ?? res.statusText,
      body?.details ?? null,
    );
  }
};

export const adminSystem = () =>
  api.get<SystemInfoResponse>("/admin/system");

// --- analytics ---

export interface AdminAnalyticsResponse {
  success: boolean;
  generated_at: string;
  totals: {
    users: number;
    active_users: number;
    admins: number;
    sessions_active: number;
    forecasts_total: number;
    forecasts_last_24h: number;
    forecasts_last_7d: number;
  };
  forecasts_by_region: Array<{ region: string; count: number }>;
  forecasts_last_14_days: Array<{ day: string; count: number }>;
  users_by_status: Array<{ status: string; count: number }>;
  recent_events: Array<{
    kind: string;
    message: string;
    timestamp: string;
    region?: string | null;
    user_email?: string | null;
  }>;
  customer_activity: Array<{
    user_id: string;
    user_email: string;
    forecast_count: number;
    last_run_at: string | null;
    regions: string[];
  }>;
}

export const adminAnalytics = () =>
  api.get<AdminAnalyticsResponse>("/admin/analytics");

// --- health (public) ---

export interface HealthReadyResponse {
  status: "ready" | "not_ready";
  model_loaded: boolean;
  data_reachable: boolean;
  mongo_configured: boolean;
  mongo_connected: boolean;
  active_region: string;
  active_model: string;
}

export const healthReady = () =>
  api.get<HealthReadyResponse>("/health/ready");

// --- training ---

export type TrainingJobStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export interface TrainingJob {
  id: string;
  user_id: string | null;
  region: string;
  model_name: string;
  hyperparameters: {
    epochs?: number;
    learning_rate?: number;
    batch_size?: number;
  };
  status: TrainingJobStatus;
  progress: number;
  message: string;
  log: string[];
  metrics: {
    mape_1h?: number;
    mape_30h?: number;
    mae_mw?: number;
    epochs_run?: number;
  };
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface TrainingJobListResponse {
  success: boolean;
  count: number;
  items: TrainingJob[];
}

export interface TrainingJobResponse {
  success: boolean;
  job: TrainingJob;
}

export const adminTrainStart = (body: {
  region: string;
  model_name?: string;
  epochs: number;
  learning_rate: number;
  batch_size: number;
}) => api.post<TrainingJobResponse>("/admin/train/start", body);

export const adminTrainList = () =>
  api.get<TrainingJobListResponse>("/admin/train/jobs");

export const adminTrainGet = (jobId: string) =>
  api.get<TrainingJobResponse>(`/admin/train/jobs/${jobId}`);