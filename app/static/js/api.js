const API_BASE = window.__EVRI_API_BASE__ || '';

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  const contentType = response.headers.get('content-type') || '';
  const payload = contentType.includes('application/json') ? await response.json() : await response.text();

  if (!response.ok) {
    const message = typeof payload === 'string' ? payload : payload?.detail || payload?.message || 'Request failed';
    const error = new Error(message);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }

  return payload;
}

export function getHealth() {
  return request('/health');
}

export function predictScenario(payload) {
  return request('/api/v1/predict', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function predictRegression(payload) {
  return request('/api/v1/predict/regression', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function sendChatMessage(message, context, conversationId) {
  return request('/api/v1/chat', {
    method: 'POST',
    body: JSON.stringify({
      message,
      conversation_id: conversationId || null,
      context: context || {},
    }),
  });
}

export function getAnalyticsSummary() {
  return request('/api/v1/analytics/summary');
}

export function getAnalyticsCharts() {
  return request('/api/v1/analytics/charts');
}

export function getSystemStatus() {
  return request('/api/v1/system/status');
}

export function getConfig() {
  return request('/api/v1/config');
}

export function getModelMetrics() {
  return request('/api/v1/model/metrics');
}

export function getFeatureImportance() {
  return request('/api/v1/model/feature-importance');
}
