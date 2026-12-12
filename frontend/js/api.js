const API_BASE = "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const contentType = res.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const message =
      (data && data.error && data.error.message) ||
      (data && data.detail) ||
      `Request failed (${res.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  getHealth: () => request("/api/health"),
  getOverview: () => request("/api/intelligence/overview"),
  getRisks: (params = {}) => {
    const q = new URLSearchParams();
    if (params.monitoring_mode) q.set("monitoring_mode", params.monitoring_mode);
    if (params.risk_status) q.set("risk_status", params.risk_status);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request(`/api/intelligence/risks${qs}`);
  },
  getDrains: (params = {}) => {
    const q = new URLSearchParams();
    if (params.monitoring_mode) q.set("monitoring_mode", params.monitoring_mode);
    if (params.risk_status) q.set("risk_status", params.risk_status);
    const qs = q.toString() ? `?${q.toString()}` : "";
    return request(`/api/drains${qs}`);
  },
  getDrainDetail: (id) => request(`/api/drains/${encodeURIComponent(id)}`),
  createDrain: (payload) =>
    request("/api/drains", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  createReading: (payload) =>
    request("/api/readings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getLatestReadings: () => request("/api/readings/latest"),
  getReports: () => request("/api/reports"),
  submitReport: (formData) =>
    request("/api/reports", {
      method: "POST",
      body: formData,
    }),
  getPriorityQueue: () => request("/api/maintenance/priority"),
  getTasks: () => request("/api/maintenance/tasks"),
  createTask: (payload) =>
    request("/api/maintenance/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateTask: (id, payload) =>
    request(`/api/maintenance/tasks/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadTaskEvidence: (id, formData) =>
    request(`/api/maintenance/tasks/${id}/evidence`, {
      method: "POST",
      body: formData,
    }),
  getAlerts: (status = "") => request(`/api/alerts${status ? `?status=${encodeURIComponent(status)}` : ""}`),
  updateAlert: (id, status) =>
    request(`/api/alerts/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
  getSimulationStatus: () => request("/api/simulation/status"),
  applyScenario: (scenario) =>
    request("/api/simulation/scenario", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario, advance_tick: true }),
    }),
};
