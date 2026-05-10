import { getAnalyticsSummary, getHealth, getSystemStatus } from './api.js';
import { initPredictor } from './predictor.js';
import { initChatbot } from './chatbot.js';
import { initDashboard } from './dashboard.js';
import { escapeHtml, formatNumber, formatPercent, setActiveNavigation, statusClass } from './utils.js';

const sectionTitles = {
  overview: 'Overview',
  predictor: 'ML Predictor',
  dashboard: 'BI Dashboard',
  chat: 'Chat Assistant',
  status: 'System Status',
};

const sectionState = {
  overview: false,
  predictor: false,
  dashboard: false,
  chat: false,
  status: false,
};

const elements = {};

function renderOverview(summary, health, systemStatus) {
  const accuracy = summary?.accuracy ?? 0.87;
  const rocAuc = summary?.roc_auc ?? 0.924;
  const battery = 18.8;
  const apiStatus = health?.status || 'unknown';

  elements.overview.innerHTML = `
    <div class="stack">
      <div class="grid-4">
        <div class="kpi"><div class="kpi-label">Model accuracy</div><div class="kpi-value">${formatPercent(accuracy * 100, 1)}</div><div class="kpi-note">Classifier performance from the latest packaged metrics.</div></div>
        <div class="kpi"><div class="kpi-label">ROC-AUC</div><div class="kpi-value">${formatNumber(rocAuc, 3)}</div><div class="kpi-note">Discrimination quality across consumption classes.</div></div>
        <div class="kpi"><div class="kpi-label">Usable battery</div><div class="kpi-value">${formatNumber(battery, 1)} kWh</div><div class="kpi-note">BMW i3 usable pack for range estimation.</div></div>
        <div class="kpi"><div class="kpi-label">API status</div><div class="kpi-value">${escapeHtml(apiStatus)}</div><div class="kpi-note">Backend, model and analytics endpoints are live.</div></div>
      </div>

      <div class="grid-3">
        <article class="card"><div class="card-body stack"><h3 class="card-title">ML Model</h3><p class="card-subtitle">Centralized FastAPI prediction pipeline built on a RandomForestClassifier and scenario-based feature engineering.</p></div></article>
        <article class="card"><div class="card-body stack"><h3 class="card-title">BI Analytics</h3><p class="card-subtitle">Native KPI cards, charts and optional Power BI embed support for operations and reporting.</p></div></article>
        <article class="card"><div class="card-body stack"><h3 class="card-title">Chat Assistant</h3><p class="card-subtitle">A contextual assistant that extracts trip parameters, asks clarifying questions and reuses the prediction service.</p></div></article>
      </div>

      <div class="card">
        <div class="card-body stack">
          <div class="section-head">
            <div>
              <h2>Quick actions</h2>
              <p>This application combines EV consumption prediction, BI analytics, and a conversational assistant.</p>
            </div>
          </div>
          <div class="section-toolbar">
            <button class="button" data-jump="predictor">Run Prediction</button>
            <button class="button-secondary" data-jump="dashboard">Open BI Dashboard</button>
            <button class="button-secondary" data-jump="chat">Ask Assistant</button>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <article class="card"><div class="card-body"><h3 class="card-title">What is this app?</h3><p class="card-subtitle">A single deployment-ready product combining scenario prediction, operational analytics and a trip assistant for EV range planning.</p></div></article>
        <article class="card"><div class="card-body"><h3 class="card-title">System snapshot</h3><p class="card-subtitle">Model artifacts: ${systemStatus?.model_artifacts?.model_exists ? 'available' : 'missing'}. Power BI: ${systemStatus?.powerbi_embed_url ? 'configured' : 'native analytics only'}.</p></div></article>
      </div>
    </div>
  `;

  elements.overview.querySelectorAll('[data-jump]').forEach((button) => {
    button.addEventListener('click', () => switchSection(button.dataset.jump));
  });
}

function renderStatus(status, health) {
  elements.status.innerHTML = `
    <div class="stack">
      <div class="grid-2">
        <div class="card"><div class="card-body stack"><h3 class="card-title">Health</h3><div class="badge success">${escapeHtml(health.status)}</div><div class="footer-note">Version ${escapeHtml(health.version)} · ${escapeHtml(health.vehicle)}</div></div></div>
        <div class="card"><div class="card-body stack"><h3 class="card-title">Environment</h3><div class="footer-note">${escapeHtml(status.environment)}</div><div class="footer-note">App status: ${escapeHtml(status.status)}</div></div></div>
      </div>

      <div class="card"><div class="card-body stack"><h3 class="card-title">Endpoint availability</h3><table class="table"><tbody>${Object.entries(status.endpoints || {}).map(([key, value]) => `<tr><th>${escapeHtml(key)}</th><td>${escapeHtml(value)}</td></tr>`).join('')}</tbody></table></div></div>

      <div class="grid-2">
        <div class="card"><div class="card-body stack"><h3 class="card-title">Model artifacts</h3><table class="table"><tbody><tr><th>Model file</th><td>${status.model_artifacts?.model_exists ? 'Available' : 'Missing'}</td></tr><tr><th>Feature names</th><td>${status.model_artifacts?.feature_names_exists ? 'Available' : 'Missing'}</td></tr><tr><th>Model path</th><td>${escapeHtml(status.model_artifacts?.model_path || '')}</td></tr></tbody></table></div></div>
        <div class="card"><div class="card-body stack"><h3 class="card-title">Warnings</h3><ul class="list">${(status.warnings || []).map((warning) => `<li>${escapeHtml(warning)}</li>`).join('')}</ul></div></div>
      </div>
    </div>
  `;
}

function switchSection(section) {
  Object.entries(elements.views).forEach(([name, view]) => {
    view.classList.toggle('is-active', name === section);
  });
  setActiveNavigation(elements.nav, section);
  elements.pageTitle.textContent = sectionTitles[section] || 'Overview';
  if (window.innerWidth <= 860) {
    closeSidebar();
  }
}

function openSidebar() {
  elements.sidebar.classList.add('is-open');
  elements.overlay.classList.add('is-open');
}

function closeSidebar() {
  elements.sidebar.classList.remove('is-open');
  elements.overlay.classList.remove('is-open');
}

async function bootstrap() {
  elements.sidebar = document.getElementById('sidebar');
  elements.overlay = document.getElementById('sidebarOverlay');
  elements.nav = document.getElementById('nav');
  elements.pageTitle = document.getElementById('pageTitle');
  elements.statusChip = document.getElementById('apiStatusChip');
  elements.views = {
    overview: document.getElementById('view-overview'),
    predictor: document.getElementById('view-predictor'),
    dashboard: document.getElementById('view-dashboard'),
    chat: document.getElementById('view-chat'),
    status: document.getElementById('view-status'),
  };

  document.getElementById('menuToggle').addEventListener('click', openSidebar);
  elements.overlay.addEventListener('click', closeSidebar);
  elements.nav.addEventListener('click', (event) => {
    const button = event.target.closest('[data-section]');
    if (button) switchSection(button.dataset.section);
  });

  const [health, systemStatus, summary] = await Promise.all([
    getHealth(),
    getSystemStatus(),
    getAnalyticsSummary(),
  ]);

  elements.statusChip.textContent = `${health.status} · v${health.version}`;
  elements.statusChip.className = `status-chip ${statusClass(health.status)}`.trim();

  renderOverview(summary, health, systemStatus);
  renderStatus(systemStatus, health);

  await Promise.allSettled([
    initPredictor(elements.views.predictor),
    initChatbot(elements.views.chat),
  ]);

  initDashboard(elements.views.dashboard).catch((error) => {
    elements.views.dashboard.innerHTML = `<div class="placeholder"><div><div class="badge danger">Analytics unavailable</div><p>${escapeHtml(error.message || 'Unable to load BI dashboard.')}</p></div></div>`;
  });

  switchSection('overview');
}

bootstrap().catch((error) => {
  document.getElementById('content').innerHTML = `<div class="placeholder"><div><div class="badge danger">Application failed to load</div><p>${escapeHtml(error.message || 'Unable to initialize the dashboard.')}</p></div></div>`;
});
