import { getAnalyticsCharts, getAnalyticsSummary, getConfig, getFeatureImportance, getModelMetrics } from './api.js';
import { escapeHtml, formatNumber, formatPercent } from './utils.js';

const BI_TABS = [
  { id: 'executive', label: 'Executive Overview', pageName: 'Executive Overview' },
  { id: 'consumption', label: 'Consumption Analysis', pageName: 'Consumption Analysis' },
  { id: 'battery', label: 'Battery & Range', pageName: 'Battery & Range' },
  { id: 'trips', label: 'Trip Patterns', pageName: 'Trip Patterns' },
  { id: 'model', label: 'Model Performance', pageName: 'Model Performance' },
];

const TAB_ICONS = {
  executive: 'Overview',
  consumption: 'Consumption',
  battery: 'Battery',
  trips: 'Trips',
  model: 'Model',
};

function createFallbackSummary() {
  return {
    total_trips: null,
    vehicle: 'Unavailable',
    model_type: 'Unavailable',
    accuracy: null,
    roc_auc: null,
    usable_battery_kwh: null,
    avg_consumption_kwh_km: null,
    high_consumption_rate: null,
    low_consumption_rate: null,
  };
}

function createFallbackCharts() {
  return {
    consumption_by_condition: [],
    range_by_soc: [],
    model_distribution: [],
    consumption_by_weather: [],
    trip_distance_buckets: [],
    season_split: [],
    metadata: {
      consumption_note: '',
      detailed_consumption_available: false,
    },
  };
}

function formatValue(value, unit = '', digits = 3) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return '—';
  }
  if (unit === '%') {
    return formatPercent(value, digits);
  }
  const number = formatNumber(value, digits);
  return unit ? `${number} ${unit}` : number;
}

function createKpiCard(label, value, helper = '', unit = '', digits = 3) {
  return `
    <article class="kpi-card">
      <div class="kpi-label">${escapeHtml(label)}</div>
      <div class="kpi-value">${escapeHtml(formatValue(value, unit, digits))}</div>
      ${helper ? `<div class="kpi-helper">${escapeHtml(helper)}</div>` : ''}
    </article>
  `;
}

function formatChartValue(item, valueKey = 'value') {
  return formatValue(item?.[valueKey], item?.unit || '', 3);
}

function renderBarChart(title, items, valueKey = 'value', subtitle = '') {
  if (!items.length) {
    return `
      <div class="chart">
        <h3 class="chart-title">${escapeHtml(title)}</h3>
        ${subtitle ? `<p class="card-subtitle">${escapeHtml(subtitle)}</p>` : ''}
        <div class="placeholder bi-placeholder-compact">
          <div>
            <div class="badge warning">No chart data</div>
            <p>Detailed data is unavailable for this chart right now.</p>
          </div>
        </div>
      </div>
    `;
  }

  const maxValue = Math.max(...items.map((item) => Number(item[valueKey]) || 0), 1);
  return `
    <div class="chart">
      <h3 class="chart-title">${escapeHtml(title)}</h3>
      ${subtitle ? `<p class="card-subtitle">${escapeHtml(subtitle)}</p>` : ''}
      <div class="chart-wrap">
        ${items.map((item) => {
          const width = ((Number(item[valueKey]) || 0) / maxValue) * 100;
          return `
            <div class="bar-row">
              <div class="bar-row-header">
                <span>${escapeHtml(item.label ?? item.soc ?? '')}</span>
                <span>${escapeHtml(formatChartValue(item, valueKey))}</span>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.max(width, 4)}%"></div></div>
            </div>
          `;
        }).join('')}
      </div>
    </div>
  `;
}

function renderRangeChart(items) {
  if (!items.length) {
    return `
      <div class="chart">
        <h3 class="chart-title">Range vs SoC</h3>
        <div class="placeholder bi-placeholder-compact">
          <div>
            <div class="badge warning">No range data</div>
            <p>SoC range cards are unavailable right now.</p>
          </div>
        </div>
      </div>
    `;
  }

  return `
    <div class="chart">
      <h3 class="chart-title">Range vs SoC</h3>
      <p class="card-subtitle">Estimated native range cards at key state-of-charge levels.</p>
      <div class="range-grid">
        ${items.map((item) => `
          <div class="range-card">
            <div class="soc">SoC ${escapeHtml(item.soc)}%</div>
            <div class="values">
              <strong>Low: ${escapeHtml(formatValue(item.low, 'km', 1))}</strong>
              <strong>High: ${escapeHtml(formatValue(item.high, 'km', 1))}</strong>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
  `;
}

function renderConsumptionNote(charts) {
  const note = charts?.metadata?.consumption_note;
  if (!note) return '';
  return `
    <div class="bi-note-card">
      <div class="badge warning">Fallback note</div>
      <p class="footer-note">${escapeHtml(note)}</p>
    </div>
  `;
}

function renderProjectInsight(summary, charts) {
  const cold = charts.consumption_by_condition?.[0]?.value ?? summary.high_consumption_rate;
  const normal = charts.consumption_by_condition?.[1]?.value ?? summary.low_consumption_rate;
  const effect = Number.isFinite(cold) && Number.isFinite(normal) && cold > normal
    ? 'Cold-weather operation increases energy consumption in the packaged dashboard sample.'
    : 'Consumption differences by condition are limited in the packaged dashboard sample.';

  return `
    <div class="card-soft">
      <h3 class="card-title">Project Insight</h3>
      <p class="card-subtitle">${escapeHtml(effect)}</p>
      <ul class="list">
        <li>Native analytics remain available even when Power BI is not configured.</li>
        <li>The packaged dashboard tracks a BMW i3 classifier workflow across 69 trips.</li>
      </ul>
    </div>
  `;
}

function renderAcademicInsight(title, body) {
  return `
    <div class="card-soft academic-insight-card">
      <div class="section-toolbar" style="justify-content:space-between;">
        <h3 class="card-title">Academic Insight</h3>
        <span class="badge neutral">${escapeHtml(title)}</span>
      </div>
      <p class="card-subtitle">${escapeHtml(body)}</p>
    </div>
  `;
}

function renderArchitectureCard() {
  const steps = ['Scenario Input', 'Feature Builder', 'ML Model', 'Range Estimate', 'BI/Chatbot Explanation'];
  return `
    <div class="card-soft architecture-card">
      <h3 class="card-title">System Architecture</h3>
      <p class="card-subtitle">End-to-end demo pipeline from scenario input to explainable dashboard output.</p>
      <div class="architecture-flow">
        ${steps.map((step) => `<div class="architecture-step">${escapeHtml(step)}</div>`).join('')}
      </div>
    </div>
  `;
}

function toPercentMetric(value) {
  return value === null || value === undefined ? null : value * 100;
}

function renderRangeComparisonRow(summary) {
  if (!summary.avg_range_summer_km && !summary.avg_range_winter_km) return '';
  const items = [
    { label: 'Summer Range', value: summary.avg_range_summer_km, unit: 'km' },
    { label: 'Winter Range', value: summary.avg_range_winter_km, unit: 'km' },
  ];
  return renderBarChart('Seasonal Range Comparison', items, 'value', 'Average estimated range by season based on packaged KPI dataset.');
}

function renderNativeExecutiveOverview(summary, charts) {
  return `
    <div class="stack">
      <div class="kpi-grid">
        ${createKpiCard('Total Trips', summary.total_trips, 'Usable trips in the packaged dataset', '', 0)}
        ${createKpiCard('Model Type', summary.model_type, 'Current ML artifact')}
        ${createKpiCard('Accuracy', toPercentMetric(summary.accuracy), 'Classification performance', '%', 0)}
        ${createKpiCard('ROC-AUC', summary.roc_auc, 'Model discrimination score')}
        ${createKpiCard('Usable Battery', summary.usable_battery_kwh, 'BMW i3 usable pack', 'kWh', 1)}
        ${createKpiCard('Avg Consumption', summary.avg_consumption_kwh_km, 'Seasonal average energy use', 'kWh/km')}
        ${createKpiCard('Total Distance', summary.total_distance_km, 'Total km logged in dataset', 'km', 0)}
        ${createKpiCard('Vehicle', summary.vehicle, 'Reference EV model')}
      </div>
      <div class="kpi-grid bi-kpi-grid-3">
        ${createKpiCard('Summer Trips', summary.summer_trips, 'Warm-season usable trips', '', 0)}
        ${createKpiCard('Winter Trips', summary.winter_trips, 'Cold-season usable trips', '', 0)}
        ${createKpiCard('Winter vs Summer ↑', summary.winter_vs_summer_pct, 'Consumption increase in winter', '%', 1)}
        ${createKpiCard('Summer Avg Range', summary.avg_range_summer_km, 'Estimated range — warm conditions', 'km', 0)}
        ${createKpiCard('Winter Avg Range', summary.avg_range_winter_km, 'Estimated range — cold conditions', 'km', 0)}
        ${createKpiCard('Low Consumption Rate', summary.low_consumption_rate, 'Efficient profile reference', 'kWh/km')}
      </div>
      ${renderRangeComparisonRow(summary)}
      ${renderProjectInsight(summary, charts)}
      ${renderAcademicInsight('Executive Overview', 'The demo combines a production Random Forest classifier, native BI KPI analytics from 69 real BMW i3 trips, and an optional Power BI embed layer in a single FastAPI deployment.')}
      ${renderArchitectureCard()}
    </div>
  `;
}

function renderNativeConsumptionAnalysis(summary, charts) {
  return `
    <div class="stack">
      <div class="kpi-grid bi-kpi-grid-3">
        ${createKpiCard('High Consumption Rate', summary.high_consumption_rate, 'Upper fallback/reference rate', 'kWh/km')}
        ${createKpiCard('Low Consumption Rate', summary.low_consumption_rate, 'Lower fallback/reference rate', 'kWh/km')}
        ${createKpiCard('Avg Consumption', summary.avg_consumption_kwh_km, 'Average KPI-backed consumption rate', 'kWh/km')}
      </div>
      ${renderConsumptionNote(charts)}
      ${renderBarChart(
        'Consumption by Condition',
        charts.consumption_by_condition || [],
        'value',
        'Average energy consumption by season (cold vs normal weather) in kWh/km.',
      )}
      ${renderBarChart(
        'Consumption by Weather',
        charts.consumption_by_weather || [],
        'value',
        'Average energy consumption grouped by recorded weather condition in kWh/km.',
      )}
      ${renderAcademicInsight('Consumption Analysis', 'This tab shows real energy-per-km values when the dashboard dataset provides them, and clearly marks fallback model rates when detailed BI consumption data is unavailable.')}
    </div>
  `;
}

function renderNativeBatteryRange(summary, charts) {
  return `
    <div class="stack">
      <div class="kpi-grid bi-kpi-grid-3">
        ${createKpiCard('Usable Battery', summary.usable_battery_kwh, 'BMW i3 usable pack for range estimation', 'kWh', 1)}
        ${createKpiCard('Low Consumption Reference', summary.low_consumption_rate, 'Reference efficient profile', 'kWh/km')}
        ${createKpiCard('High Consumption Reference', summary.high_consumption_rate, 'Reference demanding profile', 'kWh/km')}
      </div>
      ${renderRangeChart(charts.range_by_soc || [])}
      ${renderAcademicInsight('Battery & Range', 'Range cards convert usable battery energy into low-demand and high-demand native estimates so the audience can see how SoC changes operational range.')}
    </div>
  `;
}

function renderNativeTripPatterns(summary, charts) {
  return `
    <div class="stack">
      <div class="kpi-grid bi-kpi-grid-3">
        ${createKpiCard('Total Trips', summary.total_trips, 'Trips included in the native dashboard dataset', '', 0)}
        ${createKpiCard('Summer Trips', summary.summer_trips, 'Warm-season trips', '', 0)}
        ${createKpiCard('Winter Trips', summary.winter_trips, 'Cold-season trips', '', 0)}
      </div>
      ${renderBarChart(
        'Season Split',
        charts.season_split || [],
        'value',
        'Number of trips recorded per season in the packaged dataset.',
      )}
      ${renderBarChart(
        'Trip Distance Distribution',
        charts.trip_distance_buckets || [],
        'value',
        'Trip count bucketed by distance range.',
      )}
      ${renderBarChart(
        'Consumption by Weather',
        charts.consumption_by_weather || [],
        'value',
        'Average energy consumption grouped by weather condition in kWh/km.',
      )}
      ${renderAcademicInsight('Trip Patterns', 'Season split and distance distribution are derived live from the packaged trip dataset, giving a concise view of trip diversity across the 69-trip sample.')}
    </div>
  `;
}

function renderFeatureImportanceChart(importance) {
  if (!importance || !importance.length) {
    return `
      <div class="chart">
        <h3 class="chart-title">Feature Importance (Top 15)</h3>
        <div class="placeholder bi-placeholder-compact">
          <div><div class="badge warning">Non disponible</div><p>Les artefacts du modèle sont requis.</p></div>
        </div>
      </div>
    `;
  }
  const maxVal = Math.max(...importance.map((d) => d.importance), 0.001);
  return `
    <div class="chart">
      <h3 class="chart-title">Feature Importance — Top 15 (RandomForest)</h3>
      <p class="card-subtitle">Variables les plus déterminantes pour la classification haute/basse consommation.</p>
      <div class="chart-wrap" style="margin-top:14px;">
        ${importance.map((d) => {
          const w = (d.importance / maxVal) * 100;
          const pct = (d.importance * 100).toFixed(1);
          return `
            <div class="bar-row">
              <div class="bar-row-header">
                <span style="font-family:monospace;font-size:0.88rem;">${escapeHtml(d.feature)}</span>
                <span>${pct}%</span>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.max(w, 2)}%"></div></div>
            </div>
          `;
        }).join('')}
      </div>
    </div>
  `;
}

function renderNativeModelPerformance(summary, charts, metrics, importance) {
  const regression = metrics?.regression_model || { available: false };
  return `
    <div class="stack">
      <div class="kpi-grid bi-kpi-grid-3">
        ${createKpiCard('Model Type', summary.model_type, 'Packaged prediction model')}
        ${createKpiCard('Accuracy', toPercentMetric(summary.accuracy), 'Classification performance on the packaged metrics', '%', 0)}
        ${createKpiCard('ROC-AUC', summary.roc_auc, 'Classifier discrimination quality')}
      </div>
      ${regression.available ? `
        <div class="kpi-grid bi-kpi-grid-3">
          ${createKpiCard('Regression MAE', regression.mae, 'Absolute error on packaged hold-out data')}
          ${createKpiCard('Regression RMSE', regression.rmse, 'Hold-out root mean squared error')}
          ${createKpiCard('Regression R²', regression.r2, 'Variance explained on the packaged dataset')}
        </div>
      ` : ''}
      ${renderBarChart(
        'Consumption Class Distribution',
        charts.model_distribution || [],
        'value',
        'Distribution of trips by predicted consumption class.',
      )}
      ${renderFeatureImportanceChart(importance)}
      <div class="bi-note-card danger">
        <div class="badge danger">Limite du modèle</div>
        <p class="footer-note">Le classificateur utilise des taux de consommation fixes (0.107 / 0.143 kWh/km) — pas une valeur continue réelle. La régression est la prochaine évolution.</p>
      </div>
      ${renderAcademicInsight('Model Performance', regression.available
        ? 'Le démo inclut à la fois l\'évaluation du classificateur et un prototype de régression pour l\'estimation continue de Energy_per_km.'
        : 'Le classificateur RandomForest atteint 87% d\'accuracy et 0.924 ROC-AUC sur 69 trajets. La régression continue reste la prochaine évolution technique.')}
    </div>
  `;
}

function renderNativeTabContent(tabId, summary, charts, config, metrics, importance) {
  switch (tabId) {
    case 'executive':
      return renderNativeExecutiveOverview(summary, charts);
    case 'consumption':
      return renderNativeConsumptionAnalysis(summary, charts);
    case 'battery':
      return renderNativeBatteryRange(summary, charts);
    case 'trips':
      return renderNativeTripPatterns(summary, charts);
    case 'model':
      return renderNativeModelPerformance(summary, charts, metrics, importance);
    default:
      return `
        <div class="placeholder">
          <div>
            <div class="badge warning">Unknown BI tab</div>
            <p>This BI tab could not be rendered.</p>
          </div>
        </div>
      `;
  }
}

function normalizePowerBIPages(rawPages) {
  if (!rawPages || typeof rawPages !== 'object' || Array.isArray(rawPages)) {
    return {};
  }

  return Object.fromEntries(
    Object.entries(rawPages).map(([key, value]) => [String(key), typeof value === 'string' ? value.trim() : '']),
  );
}

function buildPowerBIUrl(baseUrl, pageName) {
  if (!baseUrl) return '';
  if (!pageName) return baseUrl;

  try {
    const url = new URL(baseUrl, window.location.origin);
    url.searchParams.set('pageName', pageName);
    return url.toString();
  } catch {
    const separator = baseUrl.includes('?') ? '&' : '?';
    return `${baseUrl}${separator}pageName=${encodeURIComponent(pageName)}`;
  }
}

function renderPowerBIFrame(tabId, config) {
  const embedUrl = config?.powerbi_embed_url || '';
  const pages = normalizePowerBIPages(config?.powerbi_pages);
  const matchingPageName = pages[tabId] || '';

  if (!embedUrl) {
    return '';
  }

  if (!matchingPageName) {
    return `
      <div class="bi-note-card">
        <div class="badge warning">Power BI report page</div>
        <p class="footer-note">This tab does not have a configured Power BI page. Native analytics remain available.</p>
      </div>
    `;
  }

  const url = buildPowerBIUrl(embedUrl, matchingPageName);
  return `
    <div class="card bi-powerbi-card">
      <div class="card-body stack">
        <div class="section-head">
          <div>
            <h3 class="card-title">Power BI Report Page</h3>
            <p class="card-subtitle">Mapped Power BI page: ${escapeHtml(matchingPageName)}</p>
          </div>
        </div>
        <iframe
          class="powerbi-frame"
          title="${escapeHtml(`Power BI ${matchingPageName}`)}"
          src="${escapeHtml(url)}"
          loading="lazy"
          referrerpolicy="strict-origin-when-cross-origin"
          allowfullscreen
        ></iframe>
      </div>
    </div>
  `;
}

function renderBIDashboardTabs(activeTabId) {
  return `
    <div class="bi-tabs" role="tablist" aria-label="BI dashboard tabs">
      ${BI_TABS.map((tab) => `
        <button
          type="button"
          class="bi-tab${tab.id === activeTabId ? ' is-active' : ''}"
          data-bi-tab="${escapeHtml(tab.id)}"
          role="tab"
          aria-selected="${tab.id === activeTabId ? 'true' : 'false'}"
        >
          <span class="bi-tab-label">${escapeHtml(tab.label)}</span>
          <span class="bi-tab-meta">${escapeHtml(TAB_ICONS[tab.id] || 'BI')}</span>
        </button>
      `).join('')}
    </div>
  `;
}

function renderBITabPanel(tabId, summary, charts, config, metrics, importance) {
  return `
    <div class="bi-tab-panel stack">
      ${renderNativeTabContent(tabId, summary, charts, config, metrics, importance)}
      ${renderPowerBIFrame(tabId, config)}
    </div>
  `;
}

function renderDashboardShell(container) {
  container.innerHTML = `
    <section id="bi-dashboard" class="page-section">
      <div class="section-header">
        <div>
          <p class="eyebrow">BI Dashboard</p>
          <h2>EV Consumption Analytics</h2>
          <p class="section-description">Native analytics and optional Power BI views for range, consumption, trips, and model quality.</p>
        </div>
      </div>
      <div id="biDashboardAlerts" class="stack"></div>
      <div id="biTabs"></div>
      <div id="biDashboardContent" class="bi-charts">
        <div class="placeholder">
          <div>
            <div class="badge neutral">Loading</div>
            <p>Preparing BI analytics...</p>
          </div>
        </div>
      </div>
    </section>
  `;
}

function renderAlerts(summaryError, chartsError, configError, config) {
  const alerts = [];
  if (summaryError) {
    alerts.push(`
      <div class="bi-note-card danger">
        <div class="badge danger">Summary unavailable</div>
        <p class="footer-note">${escapeHtml(summaryError.message || 'Unable to load BI summary data.')}</p>
      </div>
    `);
  }
  if (chartsError) {
    alerts.push(`
      <div class="bi-note-card danger">
        <div class="badge danger">Charts unavailable</div>
        <p class="footer-note">${escapeHtml(chartsError.message || 'Unable to load BI chart data.')}</p>
      </div>
    `);
  }
  if (configError) {
    alerts.push(`
      <div class="bi-note-card">
        <div class="badge warning">Config unavailable</div>
        <p class="footer-note">${escapeHtml(configError.message || 'Unable to load Power BI config. Native analytics remain available.')}</p>
      </div>
    `);
  }
  return alerts.join('');
}

function switchBITab(container, tabId, state) {
  state.activeTabId = tabId;
  const tabsRoot = container.querySelector('#biTabs');
  const contentRoot = container.querySelector('#biDashboardContent');
  if (!tabsRoot || !contentRoot) return;

  tabsRoot.innerHTML = renderBIDashboardTabs(tabId);
  contentRoot.innerHTML = renderBITabPanel(tabId, state.summary, state.charts, state.config, state.metrics, state.importance);
}

export async function initDashboard(container) {
  renderDashboardShell(container);

  const [summaryResult, chartsResult, configResult, metricsResult, importanceResult] = await Promise.allSettled([
    getAnalyticsSummary(),
    getAnalyticsCharts(),
    getConfig(),
    getModelMetrics(),
    getFeatureImportance(),
  ]);

  const summary = summaryResult.status === 'fulfilled' ? summaryResult.value : createFallbackSummary();
  const charts = chartsResult.status === 'fulfilled' ? chartsResult.value : createFallbackCharts();
  const config = configResult.status === 'fulfilled'
    ? { powerbi_embed_url: '', powerbi_pages: [], ...configResult.value }
    : { powerbi_embed_url: '', powerbi_pages: [] };
  const metrics = metricsResult.status === 'fulfilled' ? metricsResult.value : null;
  const importance = importanceResult.status === 'fulfilled' ? importanceResult.value : [];

  const alertsRoot = container.querySelector('#biDashboardAlerts');
  alertsRoot.innerHTML = renderAlerts(
    summaryResult.status === 'rejected' ? summaryResult.reason : null,
    chartsResult.status === 'rejected' ? chartsResult.reason : null,
    configResult.status === 'rejected' ? configResult.reason : null,
    config,
  );

  const state = {
    activeTabId: BI_TABS[0].id,
    summary,
    charts,
    config,
    metrics,
    importance,
  };

  switchBITab(container, state.activeTabId, state);

  if (!container.dataset.biTabsBound) {
    container.addEventListener('click', (event) => {
      const tabButton = event.target.closest('[data-bi-tab]');
      if (!tabButton) return;
      const nextTabId = tabButton.dataset.biTab;
      if (!nextTabId || nextTabId === state.activeTabId) return;
      switchBITab(container, nextTabId, state);
    });
    container.dataset.biTabsBound = 'true';
  }
}
