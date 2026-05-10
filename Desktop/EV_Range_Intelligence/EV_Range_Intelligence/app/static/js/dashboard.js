import { getAnalyticsCharts, getAnalyticsSummary, getConfig } from './api.js';
import { escapeHtml, formatNumber, formatPercent } from './utils.js';

function renderBarChart(title, items, valueKey = 'value') {
  const maxValue = Math.max(...items.map((item) => Number(item[valueKey]) || 0), 1);
  return `
    <div class="chart">
      <h3 class="chart-title">${escapeHtml(title)}</h3>
      <div class="chart-wrap">
        ${items.map((item) => {
          const width = ((Number(item[valueKey]) || 0) / maxValue) * 100;
          return `
            <div class="bar-row">
              <div class="bar-row-header">
                <span>${escapeHtml(item.label ?? item.soc ?? '')}</span>
                <span>${escapeHtml(formatNumber(item[valueKey], 3))}</span>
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
  return `
    <div class="chart">
      <h3 class="chart-title">Range vs SoC</h3>
      <div class="range-grid">
        ${items.map((item) => `
          <div class="range-card">
            <div class="soc">SoC ${escapeHtml(item.soc)}%</div>
            <div class="values">
              <strong>Low: ${escapeHtml(item.low)} km</strong>
              <strong>High: ${escapeHtml(item.high)} km</strong>
            </div>
          </div>
        `).join('')}
      </div>
    </div>
  `;
}

function renderInsights(summary, charts) {
  const cold = charts.consumption_by_condition?.[0]?.value ?? summary.high_consumption_rate;
  const normal = charts.consumption_by_condition?.[1]?.value ?? summary.low_consumption_rate;
  const effect = cold > normal ? 'Cold weather increases consumption.' : 'Cold weather has a mild impact in this sample.';

  return `
    <div class="card-soft">
      <h3 class="card-title">Insights</h3>
      <ul class="list">
        <li>${escapeHtml(effect)}</li>
        <li>Highway driving is modelled with a higher sustained load than city driving.</li>
        <li>Battery SoC has a near-linear effect on estimated range in this release.</li>
        <li>Model limitation: this dashboard visualizes a classifier-based range estimate rather than a true regression forecast.</li>
      </ul>
    </div>
  `;
}

function renderPowerBi(embedUrl) {
  if (embedUrl) {
    return `
      <iframe
        class="powerbi-frame"
        title="Power BI Dashboard"
        src="${escapeHtml(embedUrl)}"
        allowfullscreen
      ></iframe>
    `;
  }

  return `
    <div class="placeholder">
      <div>
        <div class="badge warning">Native analytics mode</div>
        <p>Power BI embed URL is not configured. Native analytics are shown instead.</p>
      </div>
    </div>
  `;
}

export async function initDashboard(container) {
  container.innerHTML = `
    <section id="bi-dashboard" class="page-section">
      <div class="section-header">
        <div>
          <p class="eyebrow">BI Dashboard</p>
          <h2>EV Consumption Analytics</h2>
          <p class="section-description">Key indicators from the EV range intelligence model and trip dataset.</p>
        </div>
      </div>

      <div id="biKpiGrid" class="kpi-grid">
        <div class="kpi-card loading">Loading BI KPIs...</div>
      </div>

      <div id="biCharts" class="bi-charts" style="margin-top:18px"></div>
    </section>
  `;

  const [summary, charts, config] = await Promise.all([
    getAnalyticsSummary(),
    getAnalyticsCharts(),
    getConfig(),
  ]);

  // KPI helper functions
  function formatPercentLocal(value, digits = 1) {
    return formatPercent(value * 100, digits);
  }

  function createKpiCard(label, value, helper = '') {
    const val = typeof value === 'number' ? escapeHtml(String(value)) : escapeHtml(String(value ?? '—'));
    return `
      <div class="kpi-card">
        <div class="kpi-label">${escapeHtml(label)}</div>
        <div class="kpi-value">${val}</div>
        ${helper ? `<div class="kpi-helper">${escapeHtml(helper)}</div>` : ''}
      </div>
    `;
  }

  // Build KPI grid
  const kpiGrid = document.getElementById('biKpiGrid');
  kpiGrid.innerHTML = [
    createKpiCard('Total Trips', summary.total_trips, 'Usable trips in the project dataset'),
    createKpiCard('Vehicle', summary.vehicle, 'Reference EV model'),
    createKpiCard('Model Type', summary.model_type, 'Current ML model'),
    createKpiCard('Accuracy', formatPercentLocal(summary.accuracy), 'Classification performance'),
    createKpiCard('ROC-AUC', formatNumber(summary.roc_auc, 3), 'Model discrimination score'),
    createKpiCard('Usable Battery', `${summary.usable_battery_kwh} kWh`, 'BMW i3 usable capacity'),
    createKpiCard('Avg Consumption', `${formatNumber(summary.avg_consumption_kwh_km, 3)} kWh/km`, 'Average fallback rate'),
    createKpiCard('High Consumption', `${summary.high_consumption_rate} kWh/km`, 'High consumption profile'),
    createKpiCard('Low Consumption', `${summary.low_consumption_rate} kWh/km`, 'Low consumption profile'),
  ].join('');

  // Render existing charts area below KPIs
  const chartsContainer = document.getElementById('biCharts');
  chartsContainer.innerHTML = `
    <div class="grid-2">
      ${renderRangeChart(charts.range_by_soc || [])}
      ${renderBarChart('Consumption by condition', charts.consumption_by_condition || [])}
    </div>
    <div class="grid-2" style="margin-top:14px">
      ${renderBarChart('High vs Low consumption distribution', charts.model_distribution || [])}
      ${renderInsights(summary, charts)}
    </div>
    <div class="card" style="margin-top:14px">
      <div class="card-body stack">
        <div class="section-head">
          <div>
            <h2>Power BI</h2>
            <p>Embed support is optional. If a public embed URL is configured, it appears below.</p>
          </div>
        </div>
        ${renderPowerBi(config.powerbi_embed_url)}
      </div>
    </div>
  `;
}
