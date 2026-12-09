const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const DEMO_PASSWORD_KEY = 'marketmind_demo_password';
let onAuthRequiredHandler = null;

export function getDemoPassword() {
  try {
    return sessionStorage.getItem(DEMO_PASSWORD_KEY) || '';
  } catch {
    return '';
  }
}

export function setDemoPassword(password) {
  try {
    const cleaned = String(password || '').trim();
    if (cleaned) {
      sessionStorage.setItem(DEMO_PASSWORD_KEY, cleaned);
    } else {
      sessionStorage.removeItem(DEMO_PASSWORD_KEY);
    }
  } catch {
    // Ignore storage restriction errors
  }
}

export function clearDemoPassword() {
  try {
    sessionStorage.removeItem(DEMO_PASSWORD_KEY);
  } catch {
    // Ignore storage restriction errors
  }
}

export function setOnAuthRequired(handler) {
  onAuthRequiredHandler = typeof handler === 'function' ? handler : null;
}

export class ApiError extends Error {
  constructor(message, status = 500, code = 'api_error', details = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const demoPassword = getDemoPassword();
  if (demoPassword && !headers.has('X-Demo-Password')) {
    headers.set('X-Demo-Password', demoPassword);
  }

  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers,
    });
  } catch (err) {
    throw new ApiError(
      'Unable to connect to MarketMind backend server. Ensure the Python backend is running.',
      0,
      'network_error',
    );
  }

  const text = await response.text();
  let data = {};
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { raw: text };
    }
  }

  if (!response.ok) {
    const errObj = data?.error || {};
    const msg = errObj.message || `Request failed with status ${response.status}`;
    if (response.status === 401) {
      clearDemoPassword();
      if (onAuthRequiredHandler) {
        onAuthRequiredHandler(msg);
      }
    }
    throw new ApiError(
      msg,
      response.status,
      errObj.code || 'http_error',
      errObj.details || {},
    );
  }

  return data;
}

const withBiz = (path, businessId, extraParams = {}) => {
  const params = new URLSearchParams();
  if (businessId) params.set('business_id', String(businessId));
  Object.entries(extraParams).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      params.set(k, String(v));
    }
  });
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
};

export const api = {
  // System & Preferences
  getHealth: () => request('/api/health'),
  getAiModels: () => request('/api/ai/models'),
  getPreferences: () => request('/api/preferences'),
  updatePreferences: (prefs) =>
    request('/api/preferences', { method: 'PUT', body: JSON.stringify(prefs) }),

  // Businesses
  listBusinesses: () => request('/api/businesses'),
  createBusiness: (payload) =>
    request('/api/businesses', { method: 'POST', body: JSON.stringify(payload) }),
  updateBusiness: (id, payload) =>
    request(`/api/businesses/${id}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteBusiness: (id) => request(`/api/businesses/${id}`, { method: 'DELETE' }),

  // Module 1: Dashboard
  getDashboard: (businessId, filters = {}) =>
    request(withBiz('/api/dashboard', businessId, filters)),

  // Module 2: Campaigns
  listCampaigns: (businessId) => request(withBiz('/api/campaigns', businessId)),
  getCampaign: (id, businessId) => request(withBiz(`/api/campaigns/${id}`, businessId)),
  generateCampaign: (businessId, payload) =>
    request('/api/campaigns/generate', {
      method: 'POST',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  saveCampaignEdits: (id, businessId, payload) =>
    request(`/api/campaigns/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  regenerateCampaignSection: (id, businessId, sectionKey, instructions = '') =>
    request(`/api/campaigns/${id}/regenerate-section`, {
      method: 'POST',
      body: JSON.stringify({
        business_id: businessId,
        section_key: sectionKey,
        instructions,
      }),
    }),
  compareCampaignVersions: (id, businessId, versionA, versionB) =>
    request(
      withBiz(`/api/campaigns/${id}/compare`, businessId, {
        version_a: versionA,
        version_b: versionB,
      }),
    ),
  deleteCampaign: (id, businessId) =>
    request(withBiz(`/api/campaigns/${id}`, businessId), { method: 'DELETE' }),

  // Module 3: Sales Pitches
  listPitches: (businessId) => request(withBiz('/api/sales-pitches', businessId)),
  generatePitch: (businessId, payload) =>
    request('/api/sales-pitches/generate', {
      method: 'POST',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  updatePitch: (id, businessId, payload) =>
    request(`/api/sales-pitches/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  regeneratePitchSection: (id, businessId, sectionKey, instructions = '') =>
    request(`/api/sales-pitches/${id}/regenerate-section`, {
      method: 'POST',
      body: JSON.stringify({
        business_id: businessId,
        section_key: sectionKey,
        instructions,
      }),
    }),
  deletePitch: (id, businessId) =>
    request(withBiz(`/api/sales-pitches/${id}`, businessId), { method: 'DELETE' }),

  // Module 4: Leads
  listLeads: (businessId, filters = {}) =>
    request(withBiz('/api/leads', businessId, filters)),
  createLead: (businessId, payload) =>
    request('/api/leads', {
      method: 'POST',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  updateLead: (id, businessId, payload) =>
    request(`/api/leads/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  deleteLead: (id, businessId) =>
    request(withBiz(`/api/leads/${id}`, businessId), { method: 'DELETE' }),
  importLeadsCsv: (businessId, file) => {
    const fd = new FormData();
    fd.append('business_id', String(businessId));
    fd.append('file', file);
    return request('/api/leads/import-csv', { method: 'POST', body: fd });
  },
  generateLeadFollowup: (id, businessId) =>
    request(`/api/leads/${id}/ai-followup`, {
      method: 'POST',
      body: JSON.stringify({ business_id: businessId }),
    }),

  // Module 5: Analytics
  getAnalytics: (businessId, filters = {}) =>
    request(withBiz('/api/analytics', businessId, filters)),
  addAnalyticsRecord: (businessId, payload) =>
    request('/api/analytics/records', {
      method: 'POST',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  updateAnalyticsRecord: (id, businessId, payload) =>
    request(`/api/analytics/records/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  importAnalyticsCsv: (businessId, file) => {
    const fd = new FormData();
    fd.append('business_id', String(businessId));
    fd.append('file', file);
    return request('/api/analytics/import-csv', { method: 'POST', body: fd });
  },
  deleteAnalyticsRecord: (id, businessId) =>
    request(withBiz(`/api/analytics/records/${id}`, businessId), { method: 'DELETE' }),
  explainAnalytics: (businessId, filters = {}) =>
    request('/api/analytics/explain', {
      method: 'POST',
      body: JSON.stringify({ ...filters, business_id: businessId }),
    }),

  // Module 6: RAG Knowledge Assistant
  listDocuments: (businessId) => request(withBiz('/api/rag/documents', businessId)),
  uploadDocument: (businessId, file, embeddingModel = '', replace = false) => {
    const fd = new FormData();
    fd.append('business_id', String(businessId));
    if (embeddingModel) fd.append('embedding_model', embeddingModel);
    if (replace) fd.append('replace', 'true');
    fd.append('file', file);
    return request('/api/rag/documents', { method: 'POST', body: fd });
  },
  previewDocument: (id, businessId) =>
    request(withBiz(`/api/rag/documents/${id}/preview`, businessId)),
  reindexDocument: (id, businessId, embeddingModel = '') =>
    request(`/api/rag/documents/${id}/reindex`, {
      method: 'POST',
      body: JSON.stringify({ business_id: businessId, embedding_model: embeddingModel }),
    }),
  reindexAllDocuments: (businessId, embeddingModel = '') =>
    request('/api/rag/reindex-all', {
      method: 'POST',
      body: JSON.stringify({ business_id: businessId, embedding_model: embeddingModel }),
    }),
  deleteDocument: (id, businessId) =>
    request(withBiz(`/api/rag/documents/${id}`, businessId), { method: 'DELETE' }),
  askRag: (businessId, question, topK = 5, history = []) =>
    request('/api/rag/ask', {
      method: 'POST',
      body: JSON.stringify({ business_id: businessId, question, top_k: topK, history }),
    }),

  // Saved Reports
  listReports: (businessId, filtersOrType = '') => {
    const filters =
      typeof filtersOrType === 'string'
        ? { report_type: filtersOrType }
        : (filtersOrType || {});
    return request(withBiz('/api/reports', businessId, filters));
  },
  createReport: (businessId, payload) =>
    request('/api/reports', {
      method: 'POST',
      body: JSON.stringify({ ...payload, business_id: businessId }),
    }),
  renameReport: (id, businessId, title) =>
    request(`/api/reports/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ business_id: businessId, title }),
    }),
  deleteReport: (id, businessId) =>
    request(withBiz(`/api/reports/${id}`, businessId), { method: 'DELETE' }),
};
