export const STORAGE_KEYS = {
  predictionHistory: 'evri.predictionHistory',
  chatMessages: 'evri.chatMessages',
  chatContext: 'evri.chatContext',
  conversationId: 'evri.conversationId',
};

export function readJSON(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

export function writeJSON(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // ignore storage failures in private mode
  }
}

export function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function formatNumber(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  return Number(value).toFixed(digits).replace(/\.0+$/, '');
}

export function formatPercent(value, digits = 0) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  return `${Number(value).toFixed(digits)}%`;
}

export function formatRelativeMargin(value) {
  const margin = Number(value);
  if (!Number.isFinite(margin)) {
    return '—';
  }
  return `${margin >= 0 ? '+' : ''}${formatNumber(margin, 1)} km`;
}

export function formatTime(timestamp) {
  try {
    return new Intl.DateTimeFormat(undefined, {
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(timestamp));
  } catch {
    return '';
  }
}

export function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

export function statusClass(status) {
  const value = String(status || '').toLowerCase();
  if (value.includes('healthy') || value.includes('ready') || value.includes('available')) return 'is-ok';
  if (value.includes('degraded') || value.includes('warning')) return 'is-warn';
  if (value.includes('down') || value.includes('error')) return 'is-bad';
  return '';
}

export function setActiveNavigation(navRoot, section) {
  navRoot.querySelectorAll('.nav-item').forEach((item) => {
    item.classList.toggle('is-active', item.dataset.section === section);
  });
}

export function showElement(element, shouldShow) {
  if (!element) return;
  element.classList.toggle('hidden', !shouldShow);
}
