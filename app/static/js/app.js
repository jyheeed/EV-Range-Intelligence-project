import { getAnalyticsSummary, getHealth } from './api.js';
import { initPredictor } from './predictor.js';
import { initChatbot } from './chatbot.js';
import { initDashboard } from './dashboard.js';
import { escapeHtml, formatNumber, formatPercent, setActiveNavigation, statusClass } from './utils.js';

const sectionTitles = {
  overview: 'Overview',
  predictor: 'Range Predictor',
  dashboard: 'Analytics',
  chat: 'Trip Assistant',
};

const elements = {};

function createFallbackSummary() {
  return {
    accuracy: 0.87,
    roc_auc: 0.924,
    total_trips: 69,
    model_type: 'RandomForestClassifier',
    vehicle: 'BMW i3 (60 Ah)',
    usable_battery_kwh: 18.8,
    avg_consumption_kwh_km: 0.125,
    high_consumption_rate: 0.143,
    low_consumption_rate: 0.107,
    total_distance_km: 1335.9,
    avg_range_summer_km: 175.7,
    avg_range_winter_km: 131.5,
  };
}

function createFallbackHealth() {
  return { status: 'unavailable', version: 'unknown', vehicle: 'BMW i3' };
}

function renderOverview(summary, health) {
  const accuracy = summary?.accuracy ?? 0;
  const rocAuc = summary?.roc_auc ?? 0;
  const battery = summary?.usable_battery_kwh ?? 18.8;
  const avgRange = summary?.avg_range_summer_km ?? 175.7;
  const winterRange = summary?.avg_range_winter_km ?? 131.5;
  const totalKm = summary?.total_distance_km ?? 1335.9;
  const trips = summary?.total_trips ?? 69;

  elements.overview.innerHTML = `
    <div class="stack">

      <div class="hero-banner">
        <div class="hero-glow"></div>
        <div class="hero-content">
          <div class="hero-eyebrow">Academic Project · Machine Learning</div>
          <h2 class="hero-title">BMW i3 Range Intelligence</h2>
          <p class="hero-desc">Predict your electric range, explore real consumption analytics from 69 BMW i3 trips, and get intelligent trip planning assistance — all in one platform.</p>
          <div class="hero-actions">
            <button class="btn-primary" data-jump="predictor">⚡ Predict My Range</button>
            <button class="btn-ghost" data-jump="dashboard">▦ View Analytics</button>
            <button class="btn-ghost" data-jump="chat">◈ Ask the Assistant</button>
          </div>
        </div>
        <div class="hero-stats">
          <div class="hero-stat">
            <div class="hero-stat-value">${formatNumber(avgRange, 0)} km</div>
            <div class="hero-stat-label">Avg summer range</div>
          </div>
          <div class="hero-stat-divider"></div>
          <div class="hero-stat">
            <div class="hero-stat-value">${formatNumber(winterRange, 0)} km</div>
            <div class="hero-stat-label">Avg winter range</div>
          </div>
          <div class="hero-stat-divider"></div>
          <div class="hero-stat">
            <div class="hero-stat-value">${formatNumber(battery, 1)} kWh</div>
            <div class="hero-stat-label">Usable battery</div>
          </div>
        </div>
      </div>

      <div class="overview-kpi-row">
        <div class="ov-kpi">
          <div class="ov-kpi-val">${formatPercent(accuracy * 100, 0)}</div>
          <div class="ov-kpi-label">Model accuracy</div>
        </div>
        <div class="ov-kpi">
          <div class="ov-kpi-val">${formatNumber(rocAuc, 3)}</div>
          <div class="ov-kpi-label">ROC-AUC score</div>
        </div>
        <div class="ov-kpi">
          <div class="ov-kpi-val">${trips}</div>
          <div class="ov-kpi-label">Real trips logged</div>
        </div>
        <div class="ov-kpi">
          <div class="ov-kpi-val">${formatNumber(totalKm, 0)} km</div>
          <div class="ov-kpi-label">Total distance</div>
        </div>
      </div>

      <div class="feature-grid">
        <div class="feature-card" data-jump="predictor">
          <div class="feature-icon">⚡</div>
          <h3>Range Predictor</h3>
          <p>Enter your trip distance, battery level, temperature and driving style to get an instant ML-powered range estimate.</p>
          <span class="feature-link">Try it →</span>
        </div>
        <div class="feature-card" data-jump="dashboard">
          <div class="feature-icon">▦</div>
          <h3>Analytics Dashboard</h3>
          <p>Explore KPIs, consumption by season and weather, battery range curves, and model performance — derived from 69 real trips.</p>
          <span class="feature-link">Explore →</span>
        </div>
        <div class="feature-card" data-jump="chat">
          <div class="feature-icon">◈</div>
          <h3>Trip Assistant</h3>
          <p>Describe your trip in plain language — the assistant extracts the details and tells you if you'll make it.</p>
          <span class="feature-link">Chat →</span>
        </div>
      </div>

      <div class="about-row">
        <div class="about-card">
          <h3>About this project</h3>
          <p>An end-to-end academic demo combining scenario feature engineering, a packaged Random Forest classifier, native BI reporting, and a conversational trip assistant — all served by a single FastAPI deployment.</p>
          <ul class="about-list">
            <li>69 real BMW i3 trips (Seasons A &amp; B)</li>
            <li>RandomForestClassifier — 87% accuracy, 0.924 ROC-AUC</li>
            <li>Native analytics with optional Power BI embed</li>
            <li>Natural language trip parsing (English &amp; French)</li>
          </ul>
        </div>
        <div class="about-card about-card-spec">
          <h3>Vehicle Specs</h3>
          <div class="spec-table">
            <div class="spec-row"><span>Model</span><strong>BMW i3 (60 Ah)</strong></div>
            <div class="spec-row"><span>Usable battery</span><strong>18.8 kWh</strong></div>
            <div class="spec-row"><span>Low consumption</span><strong>0.107 kWh/km</strong></div>
            <div class="spec-row"><span>High consumption</span><strong>0.143 kWh/km</strong></div>
            <div class="spec-row"><span>Summer avg range</span><strong>${formatNumber(avgRange, 0)} km</strong></div>
            <div class="spec-row"><span>Winter avg range</span><strong>${formatNumber(winterRange, 0)} km</strong></div>
          </div>
        </div>
      </div>

    </div>
  `;

  elements.overview.querySelectorAll('[data-jump]').forEach((el) => {
    el.addEventListener('click', () => switchSection(el.dataset.jump));
  });
}

function switchSection(section) {
  Object.entries(elements.views).forEach(([name, view]) => {
    view.classList.toggle('is-active', name === section);
  });
  setActiveNavigation(elements.nav, section);
  const title = sectionTitles[section] || 'Overview';
  elements.pageTitle.textContent = title;
  document.title = `BMW i3 — ${title}`;
  if (window.innerWidth <= 860) closeSidebar();
}

function openSidebar() {
  elements.sidebar?.classList.add('is-open');
  elements.overlay?.classList.add('is-open');
}

function closeSidebar() {
  elements.sidebar?.classList.remove('is-open');
  elements.overlay?.classList.remove('is-open');
}

function renderModuleFailure(container, title, error) {
  if (!container) return;
  container.innerHTML = `
    <div class="placeholder">
      <div>
        <div class="badge danger">${escapeHtml(title)}</div>
        <p>${escapeHtml(error?.message || 'This section could not be loaded.')}</p>
      </div>
    </div>
  `;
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
  };
  elements.overview = elements.views.overview;

  document.getElementById('menuToggle')?.addEventListener('click', openSidebar);
  elements.overlay?.addEventListener('click', closeSidebar);
  elements.nav?.addEventListener('click', (event) => {
    const button = event.target.closest('[data-section]');
    if (button) switchSection(button.dataset.section);
  });

  const [healthResult, summaryResult] = await Promise.allSettled([
    getHealth(),
    getAnalyticsSummary(),
  ]);

  const health = healthResult.status === 'fulfilled' ? healthResult.value : createFallbackHealth();
  const summary = summaryResult.status === 'fulfilled' ? summaryResult.value : createFallbackSummary();

  elements.statusChip.textContent = health.status === 'healthy' ? `Online · v${health.version}` : health.status;
  elements.statusChip.className = `status-chip ${statusClass(health.status)}`.trim();

  renderOverview(summary, health);

  const moduleResults = await Promise.allSettled([
    initPredictor(elements.views.predictor),
    initChatbot(elements.views.chat),
  ]);

  if (moduleResults[0]?.status === 'rejected') renderModuleFailure(elements.views.predictor, 'Predictor unavailable', moduleResults[0].reason);
  if (moduleResults[1]?.status === 'rejected') renderModuleFailure(elements.views.chat, 'Chat unavailable', moduleResults[1].reason);

  initDashboard(elements.views.dashboard).catch((error) => {
    renderModuleFailure(elements.views.dashboard, 'Analytics unavailable', error);
  });

  switchSection('overview');
}

bootstrap().catch((error) => {
  document.getElementById('content').innerHTML = `<div class="placeholder"><div><div class="badge danger">Failed to load</div><p>${escapeHtml(error.message || 'Unable to start the application.')}</p></div></div>`;
});
