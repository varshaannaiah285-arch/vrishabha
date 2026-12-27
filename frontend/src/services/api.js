const TOKEN_KEY = "vrishabha_auth_token";
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

export function apiUrl(path) {
  if (!path) return path;
  if (/^https?:\/\//i.test(path)) return path;
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalized}`;
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function apiFetch(path, options = {}) {
  const token = getStoredToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  const res = await fetch(apiUrl(path), { ...options, headers });
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const msg =
      (data && data.error && data.error.message) ||
      (data && data.detail) ||
      `Request failed (${res.status})`;
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const authApi = {
  login: (payload) =>
    apiFetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  register: (payload) =>
    apiFetch("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  logout: () => apiFetch("/api/auth/logout", { method: "POST" }),
  me: () => apiFetch("/api/auth/me"),
  forgotPassword: (email) =>
    apiFetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email }),
    }),
  phoneStatus: () => apiFetch("/api/auth/phone/status"),
  sendPhoneOtp: (payload) =>
    apiFetch("/api/auth/phone/send-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  verifyPhoneOtp: (payload) =>
    apiFetch("/api/auth/phone/verify-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  completePhoneRegistration: (payload) =>
    apiFetch("/api/auth/phone/complete-registration", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};

export const dashboardApi = {
  getSummary: () => apiFetch("/api/dashboard/summary"),
  getDrains: (params = {}) => {
    const q = new URLSearchParams();
    if (params.zone) q.set("zone", params.zone);
    if (params.monitoring_mode) q.set("monitoring_mode", params.monitoring_mode);
    if (params.risk_status) q.set("risk_status", params.risk_status);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/drains${qs}`);
  },
  getDrainDetail: (drainId) => apiFetch(`/api/drains/${encodeURIComponent(drainId)}`),
  createReading: (payload) =>
    apiFetch("/api/readings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getLatestReadings: () => apiFetch("/api/readings/latest"),
  getOverview: () => apiFetch("/api/intelligence/overview"),
  getRisks: () => apiFetch("/api/intelligence/risks"),
  getAnalyticsSeries: (params = {}) => {
    const q = new URLSearchParams();
    if (params.zone) q.set("zone", params.zone);
    if (params.drain_id) q.set("drain_id", params.drain_id);
    if (params.risk_level) q.set("risk_level", params.risk_level);
    if (params.date_from) q.set("date_from", params.date_from);
    if (params.date_to) q.set("date_to", params.date_to);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/intelligence/analytics/series${qs}`);
  },
  getAlerts: (status = "") => apiFetch(`/api/alerts${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  updateAlert: (id, status) =>
    apiFetch(`/api/alerts/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
  getMaintenanceTasks: (params = {}) => {
    const q = new URLSearchParams();
    if (params.status) q.set("status", params.status);
    if (params.drain_id) q.set("drain_id", params.drain_id);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/maintenance/tasks${qs}`);
  },
  createTask: (payload) =>
    apiFetch("/api/maintenance/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateTask: (id, payload) =>
    apiFetch(`/api/maintenance/tasks/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadTaskEvidence: (id, formData) =>
    apiFetch(`/api/maintenance/tasks/${id}/evidence`, {
      method: "POST",
      body: formData,
    }),
  getPriority: () => apiFetch("/api/maintenance/priority"),
  getReports: (params = {}) => {
    const q = new URLSearchParams();
    if (params.status) q.set("status", params.status);
    if (params.risk_level) q.set("risk_level", params.risk_level);
    if (params.location) q.set("location", params.location);
    if (params.date_from) q.set("date_from", params.date_from);
    if (params.date_to) q.set("date_to", params.date_to);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return apiFetch(`/api/reports${qs}`);
  },
  getReportDetail: (id) => apiFetch(`/api/reports/${id}`),
  submitReport: (formData) =>
    apiFetch("/api/reports", {
      method: "POST",
      body: formData,
    }),
  updateReportStatus: (id, payload) =>
    apiFetch(`/api/reports/${id}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getSimulationStatus: () => apiFetch("/api/simulation/status"),
  applyScenario: (scenario) =>
    apiFetch("/api/simulation/scenario", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario, advance_tick: true }),
    }),
  simulateTick: () => apiFetch("/api/simulation/tick", { method: "POST" }),
  runCustomScenario: (payload) =>
    apiFetch("/api/simulation/custom", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getAssistantLanguages: () => apiFetch("/api/assistant/languages"),
  understandVoiceReport: (payload) =>
    apiFetch("/api/assistant/understand-report", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  queryAssistant: (payload) =>
    apiFetch("/api/assistant/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  transcribeAudio: (formData) =>
    apiFetch("/api/assistant/transcribe", {
      method: "POST",
      body: formData,
    }),
  reverseGeocode: (lat, lon) =>
    apiFetch(`/api/assistant/reverse-geocode?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}`),
  getSettings: () => apiFetch("/api/settings"),
  updateSettings: (payload) =>
    apiFetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateProfile: (payload) =>
    apiFetch("/api/settings/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  changePassword: (payload) =>
    apiFetch("/api/settings/password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  adminListUsers: () => apiFetch("/api/admin/users"),
  adminUpdateUser: (userId, payload) =>
    apiFetch(`/api/admin/users/${userId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};
