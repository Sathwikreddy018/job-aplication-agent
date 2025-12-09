// src/services/api.js

// Base URL for the FastAPI backend
const BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

// Helper to handle JSON responses and throw useful errors
async function handleJson(res) {
  let data = null;

  try {
    data = await res.json();
  } catch {
    // response has no/invalid JSON body
  }

  if (!res.ok) {
    let message = `HTTP ${res.status}`;

    if (data) {
      // If backend returns plain string
      if (typeof data === "string") {
        message = data;
      }
      // Common pattern: { error: "..." }
      else if (typeof data.error === "string") {
        message = data.error;
      }
      // FastAPI style: { detail: "..." }
      else if (typeof data.detail === "string") {
        message = data.detail;
      }
      // FastAPI validation: { detail: [ { msg: "...", ... }, ... ] }
      else if (Array.isArray(data.detail) && data.detail.length > 0) {
        const first = data.detail[0];
        if (typeof first === "string") {
          message = first;
        } else if (first && typeof first.msg === "string") {
          message = first.msg;
        }
      }
    }

    throw new Error(message);
  }

  // For successful responses, return parsed JSON (or empty object)
  return data ?? {};
}

// Core API object
export const api = {
  // =========================
  // USER
  // =========================
  // NOTE: fixed signature to match usage: api.createUser({ email })
  async createUser({ email, role_titles = [] }) {
    const res = await fetch(`${BASE_URL}/api/v1/users`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, role_titles }),
    });
    return handleJson(res);
  },

  // Given an email, look up an existing user
  async lookupUser(email) {
    const res = await fetch(
      `${BASE_URL}/api/v1/users/lookup?email=${encodeURIComponent(email)}`
    );
    return handleJson(res);
  },

  // Me endpoint (X-User-ID required)
  async getCurrentUser(userId) {
    const res = await fetch(`${BASE_URL}/api/v1/users/me`, {
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  async updatePreferences(userId, prefs) {
    const res = await fetch(`${BASE_URL}/api/v1/users/me/preferences`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-User-ID": userId,
      },
      body: JSON.stringify(prefs),
    });
    return handleJson(res);
  },

  async exportUserData(userId) {
    const res = await fetch(`${BASE_URL}/api/v1/users/me/export`, {
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  async deleteUser(userId) {
    const res = await fetch(`${BASE_URL}/api/v1/users/me`, {
      method: "DELETE",
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  // =========================
  // APPLICATIONS
  // =========================
  async createApplication(userId, appData) {
    const res = await fetch(`${BASE_URL}/api/v1/applications`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-ID": userId,
      },
      body: JSON.stringify(appData),
    });
    return handleJson(res);
  },

  async listApplications(userId, params = {}) {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset) qs.set("offset", String(params.offset));

    const res = await fetch(
      `${BASE_URL}/api/v1/applications?${qs.toString()}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async getApplication(userId, appId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/applications/${encodeURIComponent(appId)}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async updateApplication(userId, appId, updateData) {
    const res = await fetch(
      `${BASE_URL}/api/v1/applications/${encodeURIComponent(appId)}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId,
        },
        body: JSON.stringify(updateData),
      }
    );
    return handleJson(res);
  },

  async deleteApplication(userId, appId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/applications/${encodeURIComponent(appId)}`,
      {
        method: "DELETE",
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async getApplicationStats(userId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/applications/stats/summary`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  // =========================
  // RESUME OPERATIONS
  // =========================
  async uploadResume(userId, file) {
    const formData = new FormData();
    formData.append("file", file);

    const res = await fetch(`${BASE_URL}/api/v1/resume/upload`, {
      method: "POST",
      headers: {
        "X-User-ID": userId,
      },
      body: formData,
    });
    return handleJson(res);
  },

  async listResumes(userId) {
    const res = await fetch(`${BASE_URL}/api/v1/resume`, {
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  async getResume(userId, resumeId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/resume/${encodeURIComponent(resumeId)}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async downloadResumePdf(userId, resumeId, template = "professional") {
    const url = `${BASE_URL}/api/v1/resume/${encodeURIComponent(
      resumeId
    )}/download?template=${encodeURIComponent(template)}`;
    const res = await fetch(url, {
      headers: { "X-User-ID": userId },
    });
    if (!res.ok) {
      throw new Error("Failed to download PDF");
    }
    const blob = await res.blob();
    return blob;
  },

  async deleteResume(userId, resumeId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/resume/${encodeURIComponent(resumeId)}`,
      {
        method: "DELETE",
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  // =========================
  // SCORE RESUME (rerouted to quick-score)
  // =========================
  // This used to call /resume/{id}/score (which is crashing).
  // Now it reuses the quick-score endpoint under the hood.
  async scoreResume(
    userId,
    resumeId,
    { job_id = undefined, job_description = undefined } = {}
  ) {
    // If no job description given, use a generic one so backend has context
    const desc =
      job_description ||
      "Generic ATS screening for this resume against typical tech job requirements.";

    let url = `${BASE_URL}/api/v1/optimize/quick-score?resume_id=${encodeURIComponent(
      resumeId
    )}`;

    if (job_id) {
      url += `&job_id=${encodeURIComponent(job_id)}`;
    } else if (desc) {
      url += `&job_description=${encodeURIComponent(
        desc
      )}&job_title=${encodeURIComponent("Generic Role")}`;
    }

    const res = await fetch(url, {
      method: "POST",
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  // =========================
  // OPTIMIZE RESUME (LLM)
  // =========================
  async optimizeResume(
    userId,
    resumeId,
    { job_id = undefined, job_description = undefined } = {}
  ) {
    // Backend route: POST /api/v1/optimize
    const res = await fetch(`${BASE_URL}/api/v1/optimize`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-ID": userId,
      },
      body: JSON.stringify({
        resume_id: resumeId,
        job_id,
        job_description,
        // use backend defaults for target_score, preserve_formatting, etc.
      }),
    });
    return handleJson(res);
  },

  async generateCoverLetter(userId, resumeId, jobId, tone = "professional") {
    const res = await fetch(`${BASE_URL}/api/v1/optimize/cover-letter`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-ID": userId,
      },
      body: JSON.stringify({
        resume_id: resumeId,
        job_id: jobId,
        tone,
      }),
    });
    return handleJson(res);
  },

  async rewriteBullet(
    userId,
    bullet,
    { job_id = undefined, keywords = undefined, context = undefined } = {}
  ) {
    const body = { bullet, job_id, keywords, context };
    const res = await fetch(
      `${BASE_URL}/api/v1/optimize/rewrite/bullet`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId,
        },
        body: JSON.stringify(body),
      }
    );
    return handleJson(res);
  },

  async rewriteSummary(userId, summary, jobId, years_experience = undefined) {
    const res = await fetch(
      `${BASE_URL}/api/v1/optimize/rewrite/summary`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId,
        },
        body: JSON.stringify({
          summary,
          job_id: jobId,
          years_experience,
        }),
      }
    );
    return handleJson(res);
  },

  async suggestSkills(userId, resumeId, jobId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/optimize/suggest/skills`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId,
        },
        body: JSON.stringify({ resume_id: resumeId, job_id: jobId }),
      }
    );
    return handleJson(res);
  },

  async getResumeVersions(userId, resumeId, { limit = 10 } = {}) {
    const qs = new URLSearchParams();
    qs.set("resume_id", resumeId);
    qs.set("limit", String(limit));

    const res = await fetch(
      `${BASE_URL}/api/v1/optimize/versions?${qs.toString()}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async getResumeVersion(userId, versionId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/optimize/versions/${encodeURIComponent(
        versionId
      )}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  // =========================
  // QUICK ATS SCORE (optimize/quick-score) – used by Jobs/Optimize pages
  // =========================
  async quickScore(
    userId,
    resumeId,
    jobId = undefined,
    jobDescription = undefined,
    jobTitle = "Target Position"
  ) {
    let url = `${BASE_URL}/api/v1/optimize/quick-score?resume_id=${encodeURIComponent(
      resumeId
    )}`;

    if (jobId) {
      url += `&job_id=${encodeURIComponent(jobId)}`;
    } else if (jobDescription) {
      url += `&job_description=${encodeURIComponent(
        jobDescription
      )}&job_title=${encodeURIComponent(jobTitle)}`;
    }

    const res = await fetch(url, {
      method: "POST",
      headers: { "X-User-ID": userId },
    });
    return handleJson(res);
  },

  // =========================
  // SEARCH PREFERENCES
  // =========================
  async getSearchPreferences(userId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/users/me/preferences`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async updateSearchPreferences(userId, prefs) {
    const res = await fetch(
      `${BASE_URL}/api/v1/users/me/preferences`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId },
        body: JSON.stringify(prefs),
      }
    );
    return handleJson(res);
  },

  // =========================
  // JOB SEARCH
  // =========================
  async searchJobs(userId, searchBody, { saveResults = false } = {}) {
    const res = await fetch(
      `${BASE_URL}/api/v1/jobs/search?save_results=${
        saveResults ? "true" : "false"
      }`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-User-ID": userId,
        },
        body: JSON.stringify(searchBody),
      }
    );
    return handleJson(res);
  },

  async saveJob(userId, job) {
    const res = await fetch(`${BASE_URL}/api/v1/jobs/save`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-User-ID": userId },
      body: JSON.stringify(job),
    });
    return handleJson(res);
  },

  async listSavedJobs(userId, { source, search, limit, offset, days } = {}) {
    const qs = new URLSearchParams();
    if (source) qs.set("source", source);
    if (search) qs.set("search", search);
    if (limit) qs.set("limit", String(limit));
    if (offset) qs.set("offset", String(offset));
    if (days) qs.set("days", String(days));

    const res = await fetch(
      `${BASE_URL}/api/v1/jobs?${qs.toString()}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async getJob(userId, jobId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/jobs/${encodeURIComponent(jobId)}`,
      {
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },

  async deleteJob(userId, jobId) {
    const res = await fetch(
      `${BASE_URL}/api/v1/jobs/${encodeURIComponent(jobId)}`,
      {
        method: "DELETE",
        headers: { "X-User-ID": userId },
      }
    );
    return handleJson(res);
  },
};

// Convenience named exports
export const createUser = (...args) => api.createUser(...args);
export const lookupUser = (...args) => api.lookupUser(...args);
export const getCurrentUser = (...args) => api.getCurrentUser(...args);
export const updatePreferences = (...args) =>
  api.updatePreferences(...args);
export const exportUserData = (...args) => api.exportUserData(...args);
export const deleteUser = (...args) => api.deleteUser(...args);

export const createApplication = (...args) =>
  api.createApplication(...args);
export const listApplications = (...args) =>
  api.listApplications(...args);
export const getApplication = (...args) =>
  api.getApplication(...args);
export const updateApplication = (...args) =>
  api.updateApplication(...args);
export const deleteApplication = (...args) =>
  api.deleteApplication(...args);
export const getApplicationStats = (...args) =>
  api.getApplicationStats(...args);

export const uploadResume = (...args) => api.uploadResume(...args);
export const listResumes = (...args) => api.listResumes(...args);
export const getResume = (...args) => api.getResume(...args);
export const downloadResumePdf = (...args) =>
  api.downloadResumePdf(...args);
export const deleteResume = (...args) => api.deleteResume(...args);
export const scoreResume = (...args) => api.scoreResume(...args);

export const optimizeResume = (...args) =>
  api.optimizeResume(...args);
export const generateCoverLetter = (...args) =>
  api.generateCoverLetter(...args);
export const rewriteBullet = (...args) => api.rewriteBullet(...args);
export const rewriteSummary = (...args) =>
  api.rewriteSummary(...args);
export const suggestSkills = (...args) =>
  api.suggestSkills(...args);
export const getResumeVersions = (...args) =>
  api.getResumeVersions(...args);
export const getResumeVersion = (...args) =>
  api.getResumeVersion(...args);
export const quickScore = (...args) => api.quickScore(...args);

export const getSearchPreferences = (...args) =>
  api.getSearchPreferences(...args);
export const updateSearchPreferences = (...args) =>
  api.updateSearchPreferences(...args);

export const searchJobs = (...args) => api.searchJobs(...args);
export const saveJob = (...args) => api.saveJob(...args);
export const listSavedJobs = (...args) =>
  api.listSavedJobs(...args);
export const getJob = (...args) => api.getJob(...args);
export const deleteJob = (...args) => api.deleteJob(...args);

// Default export
export default api;
