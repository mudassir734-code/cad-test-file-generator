// Thin HTTP client for the CAD Generator API.

export class ApiError extends Error {
  constructor(status, detail, issues = []) {
    super(detail);
    this.status = status;
    this.issues = issues;
  }
}

async function parseError(response) {
  let body = {};
  try { body = await response.json(); } catch { /* non-JSON error */ }
  if (Array.isArray(body.detail)) {
    // FastAPI/pydantic schema errors
    const issues = body.detail.map((d) => `${d.loc.slice(1).join(".")}: ${d.msg}`);
    return new ApiError(response.status, "Invalid input.", issues);
  }
  return new ApiError(response.status, body.detail || response.statusText, body.issues || []);
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) throw await parseError(response);
  return response;
}

const json = (path, options) => request(path, options).then((r) => r.json());

function filenameFrom(response, fallback) {
  const header = response.headers.get("Content-Disposition") || "";
  const match = header.match(/filename="?([^"]+)"?/);
  return match ? match[1] : fallback;
}

async function asFile(response, fallback) {
  return { blob: await response.blob(), filename: filenameFrom(response, fallback) };
}

export const api = {
  health: () => json("/api/health"),
  materials: () => json("/api/materials"),
  formats: () => json("/api/formats"),
  preview: (plate) => json("/api/plates/preview", { method: "POST", body: JSON.stringify(plate) }),
  generate: async (plate) =>
    asFile(await request("/api/plates/generate", { method: "POST", body: JSON.stringify(plate) }), "part.zip"),
  jobs: (limit = 50) => json(`/api/jobs?limit=${limit}`),
  downloadJob: async (id) => asFile(await request(`/api/jobs/${id}/download`), "part.zip"),
  deleteJob: (id) => request(`/api/jobs/${id}`, { method: "DELETE" }),
};
