import { getModelMetrics, predictRegression, predictScenario } from './api.js';
import { escapeHtml, formatNumber, formatPercent, formatRelativeMargin, readJSON, writeJSON, STORAGE_KEYS } from './utils.js';

const HISTORY_LIMIT = 5;

const DEMO_SCENARIOS = [
  {
    id: 'winter-highway',
    label: '❄️ Hiver · Autoroute',
    values: { distance: 45, duration: 32, soc_start: 60, ambient_temp: -5, cabin_temp: 22, drive_style: 'highway', terrain: 'hilly' },
  },
  {
    id: 'summer-city',
    label: '☀️ Été · Ville',
    values: { distance: 22, duration: 42, soc_start: 80, ambient_temp: 22, cabin_temp: 22, drive_style: 'city', terrain: 'flat' },
  },
  {
    id: 'mountain-cold',
    label: '⛰️ Montagne · Froid',
    values: { distance: 62, duration: 70, soc_start: 54, ambient_temp: 2, cabin_temp: 22, drive_style: 'mixed', terrain: 'mountain' },
  },
  {
    id: 'spring-mixed',
    label: '🌤️ Printemps · Mixte',
    values: { distance: 36, duration: 43, soc_start: 72, ambient_temp: 14, cabin_temp: 21, drive_style: 'mixed', terrain: 'hilly' },
  },
];

function createMetric(label, value, note = '') {
  return `
    <div class="metric">
      <div class="label">${escapeHtml(label)}</div>
      <div class="value">${escapeHtml(value)}</div>
      ${note ? `<div class="kpi-note">${escapeHtml(note)}</div>` : ''}
    </div>
  `;
}

function renderProbabilityGauge(highProb, lowProb) {
  const highPct = Math.round(highProb * 100);
  const lowPct = Math.round(lowProb * 100);
  const dominant = highPct >= lowPct ? 'HIGH' : 'LOW';
  return `
    <div class="prob-gauge">
      <div class="prob-gauge-label">Classifier probability split</div>
      <div class="prob-track-wrap">
        <div class="prob-seg low" style="width:${lowPct}%">
          ${lowPct >= 20 ? `<span>LOW ${lowPct}%</span>` : ''}
        </div>
        <div class="prob-seg high" style="width:${highPct}%">
          ${highPct >= 20 ? `<span>HIGH ${highPct}%</span>` : ''}
        </div>
      </div>
      <div class="prob-gauge-foot">
        <span>LOW — ${lowPct}%</span>
        <span class="prob-dominant ${dominant.toLowerCase()}">${dominant} dominates</span>
        <span>HIGH — ${highPct}%</span>
      </div>
    </div>
  `;
}

function renderRegressionResult(regression) {
  if (!regression) return '';
  return `
    <div class="card-soft">
      <div class="section-toolbar" style="justify-content:space-between;">
        <h3 class="card-title">Regression prototype</h3>
        <span class="badge success">${escapeHtml(regression.model_type)}</span>
      </div>
      <div class="metric-row" style="margin-top:14px;">
        ${createMetric('Energy per km', `${formatNumber(regression.predicted_energy_per_km, 4)} kWh/km`, 'Continuous target')}
        ${createMetric('Estimated range', `${formatNumber(regression.estimated_range_km, 1)} km`, 'Prototype estimate')}
      </div>
      ${regression.warning ? `<div class="bi-note-card" style="margin-top:12px;"><div class="badge warning">Extrapolation</div><p class="footer-note">${escapeHtml(regression.warning)}</p></div>` : ''}
    </div>
  `;
}

function renderSeasonComparison(payload, winterPred, summerPred) {
  if (!winterPred || !summerPred) return '';
  const diff = Math.abs(winterPred.estimated_range_km - summerPred.estimated_range_km);
  const pct = summerPred.estimated_range_km > 0
    ? Math.round((diff / summerPred.estimated_range_km) * 100)
    : 0;
  return `
    <div class="season-compare-card">
      <h3 class="card-title">Été vs Hiver — même trajet (${formatNumber(payload.distance, 0)} km)</h3>
      <div class="season-compare-grid">
        <div class="season-col summer">
          <div class="season-icon">☀️</div>
          <div class="season-name">Été (+22°C)</div>
          <div class="season-range">${formatNumber(summerPred.estimated_range_km, 1)} km</div>
          <div class="season-class">${escapeHtml(summerPred.prediction)}</div>
        </div>
        <div class="season-vs">
          <div class="season-diff-val">−${formatNumber(diff, 0)} km</div>
          <div class="season-diff-pct">−${pct}%</div>
          <div class="season-diff-label">en hiver</div>
        </div>
        <div class="season-col winter">
          <div class="season-icon">❄️</div>
          <div class="season-name">Hiver (−5°C)</div>
          <div class="season-range">${formatNumber(winterPred.estimated_range_km, 1)} km</div>
          <div class="season-class">${escapeHtml(winterPred.prediction)}</div>
        </div>
      </div>
      <p class="footer-note" style="margin-top:12px;">Même distance · même SoC · même style — seule la température change. Illustre l'impact du chauffage électrique sur l'autonomie.</p>
    </div>
  `;
}

function renderResult(container, prediction, payload, regression = null) {
  const margin = prediction.estimated_range_km - payload.distance;
  const safe = margin >= 0;
  const badgeClass = safe ? 'success' : 'danger';

  container.innerHTML = `
    <div class="result-panel">
      <div class="card-soft result-hero">
        <div class="result-hero-top">
          <div class="badge ${badgeClass}">${safe ? '✓ Trajet possible' : '⚠ Risque autonomie'}</div>
          <span class="badge neutral">${escapeHtml(prediction.prediction)}</span>
        </div>
        <div class="result-value">${formatNumber(prediction.estimated_range_km, 1)} km</div>
        <div class="result-meta">${escapeHtml(prediction.scenario_summary)}</div>
      </div>

      ${renderProbabilityGauge(prediction.high_probability, prediction.low_probability)}

      <div class="metric-row">
        ${createMetric('Confiance', formatPercent(prediction.confidence * 100, 0))}
        ${createMetric('Énergie disponible', `${formatNumber(prediction.energy_available_kwh, 1)} kWh`)}
        ${createMetric('Consommation', `${formatNumber(prediction.estimated_consumption_kwh_km, 3)} kWh/km`)}
        ${createMetric('Charge climatique', `${formatNumber(prediction.climate_load_kw, 2)} kW`)}
        ${createMetric('Marge autonomie', formatRelativeMargin(margin), safe ? 'Trajet confortable' : 'Recharge recommandée')}
        ${createMetric('Style / Terrain', `${escapeHtml(prediction.driving_style)} / ${escapeHtml(prediction.terrain)}`)}
      </div>

      <div id="seasonCompareSlot"></div>

      ${renderRegressionResult(regression)}

      <div class="card-soft">
        <h3 class="card-title">Conseils pratiques</h3>
        <ul class="list">
          ${(prediction.notes || []).map((note) => `<li>${escapeHtml(note)}</li>`).join('')}
        </ul>
      </div>

      <button class="btn-ghost compare-btn" id="compareSeasonBtn" style="width:100%;">
        ⚡ Comparer Été vs Hiver pour ce trajet
      </button>
    </div>
  `;

  container.querySelector('#compareSeasonBtn')?.addEventListener('click', async () => {
    const btn = container.querySelector('#compareSeasonBtn');
    btn.disabled = true;
    btn.textContent = 'Calcul en cours…';
    try {
      const winterPayload = { ...payload, ambient_temp: -5, cabin_temp: 22 };
      const summerPayload = { ...payload, ambient_temp: 22, cabin_temp: 22 };
      const [winterPred, summerPred] = await Promise.all([
        predictScenario(winterPayload),
        predictScenario(summerPayload),
      ]);
      const slot = container.querySelector('#seasonCompareSlot');
      if (slot) slot.innerHTML = renderSeasonComparison(payload, winterPred, summerPred);
      btn.remove();
    } catch {
      btn.textContent = 'Comparaison indisponible';
    }
  });
}

function renderLoading(container) {
  container.innerHTML = `
    <div class="placeholder" style="min-height:160px;">
      <div>
        <div class="spinner"></div>
        <p style="margin-top:14px;color:var(--muted);">Prédiction en cours…</p>
      </div>
    </div>
  `;
}

function readHistory() {
  return readJSON(STORAGE_KEYS.predictionHistory, []);
}

function saveHistory(entry) {
  const history = [entry, ...readHistory()].slice(0, HISTORY_LIMIT);
  writeJSON(STORAGE_KEYS.predictionHistory, history);
  return history;
}

function renderHistory(container) {
  const history = readHistory();
  if (!history.length) {
    container.innerHTML = '<div class="placeholder" style="min-height:80px;font-size:0.88rem;">L\'historique apparaîtra après votre première prédiction.</div>';
    return;
  }
  container.innerHTML = history.map((item) => `
    <article class="card-soft">
      <div class="section-toolbar" style="justify-content:space-between;">
        <strong>${escapeHtml(item.label)}</strong>
        <span class="badge ${item.prediction === 'HIGH CONSUMPTION' ? 'danger' : 'success'}">${escapeHtml(item.prediction)}</span>
      </div>
      <div class="kpi-note" style="margin-top:4px;">${escapeHtml(item.scenario)}</div>
      <div style="margin-top:10px;display:grid;gap:4px;">
        <div style="font-size:0.88rem;">Autonomie : <strong>${escapeHtml(item.estimated_range)}</strong></div>
        <div style="font-size:0.88rem;">Confiance : <strong>${escapeHtml(item.confidence)}</strong></div>
        <div style="font-size:0.88rem;">Marge : <strong>${escapeHtml(item.margin)}</strong></div>
      </div>
    </article>
  `).join('');
}

function renderModelSummary(container, metrics) {
  const regression = metrics?.regression_model || { available: false };
  container.innerHTML = `
    <div class="grid-3">
      <article class="card demo-summary-card">
        <div class="card-body stack">
          <h3 class="card-title">Modèle en production</h3>
          <div class="metric-row demo-metric-row">
            ${createMetric('Accuracy', formatPercent((metrics?.current_model?.accuracy || 0) * 100, 0))}
            ${createMetric('ROC-AUC', formatNumber(metrics?.current_model?.roc_auc || 0, 3))}
          </div>
          <p class="footer-note">RandomForestClassifier — classification binaire haute/basse consommation.</p>
        </div>
      </article>
      <article class="card demo-summary-card">
        <div class="card-body stack">
          <h3 class="card-title">Prototype Régression</h3>
          ${regression.available ? `
            <div class="metric-row demo-metric-row">
              ${createMetric('MAE', formatNumber(regression.mae, 4))}
              ${createMetric('R²', formatNumber(regression.r2, 3))}
            </div>
            <p class="footer-note">${escapeHtml(regression.notes || 'Régression disponible.')}</p>
          ` : `
            <p class="card-subtitle">Prototype disponible mais R²=0.50 insuffisant pour la production. Exposé à titre démonstratif.</p>
          `}
        </div>
      </article>
      <article class="card demo-summary-card">
        <div class="card-body stack">
          <h3 class="card-title">Recommandation démo</h3>
          <p class="card-subtitle">Modèle recommandé : <strong>${escapeHtml(metrics?.recommended_model_for_demo || 'classifier')}</strong>.</p>
          <p class="footer-note">Le classificateur explique le pipeline de production. La régression illustre la prochaine évolution vers une estimation continue kWh/km.</p>
        </div>
      </article>
    </div>
  `;
}

function renderForm(container) {
  container.innerHTML = `
    <div class="stack">
      <div id="modelSummaryCards" class="stack">
        <div class="placeholder bi-placeholder-compact">
          <div><div class="spinner"></div><p style="margin-top:12px;color:var(--muted);">Chargement des métriques…</p></div>
        </div>
      </div>

      <div class="card predictor-panel">
        <div class="card-header">
          <div class="section-head">
            <div>
              <p class="eyebrow">BMW i3 · Machine Learning</p>
              <h2>Prédiction d'autonomie</h2>
              <p>Renseignez votre trajet. Le modèle prédit si la consommation sera haute ou basse et estime votre autonomie en km.</p>
            </div>
            <div class="section-toolbar">
              <button class="btn-ghost" data-action="reset">Réinitialiser</button>
              <button class="btn-primary" data-action="predict">⚡ Prédire</button>
            </div>
          </div>
        </div>
        <div class="card-body stack">
          <div class="demo-scenarios">
            ${DEMO_SCENARIOS.map((s) => `<button type="button" class="prompt-chip" data-demo-scenario="${escapeHtml(s.id)}">${escapeHtml(s.label)}</button>`).join('')}
          </div>
          <form id="predictorForm" class="stack" novalidate>
            <div class="form-grid">
              <div class="field"><label>Distance (km)</label><input name="distance" type="number" min="1" max="500" step="0.1" required value="45"></div>
              <div class="field"><label>Durée (minutes)</label><input name="duration" type="number" min="1" step="0.1" required value="38"></div>
              <div class="field"><label>Batterie SoC (%)</label><input name="soc_start" type="number" min="5" max="100" step="0.1" required value="60"></div>
              <div class="field"><label>Température ambiante (°C)</label><input name="ambient_temp" type="number" step="0.1" required value="-5"></div>
              <div class="field"><label>Température habitacle (°C)</label><input name="cabin_temp" type="number" min="16" max="30" step="0.1" value="22"></div>
              <div class="field"><label>Style de conduite</label>
                <select name="drive_style">
                  <option value="city">Ville (City)</option>
                  <option value="mixed" selected>Mixte (Mixed)</option>
                  <option value="highway">Autoroute (Highway)</option>
                </select>
              </div>
              <div class="field"><label>Terrain</label>
                <select name="terrain">
                  <option value="flat">Plat (Flat)</option>
                  <option value="hilly" selected>Vallonné (Hilly)</option>
                  <option value="mountain">Montagne (Mountain)</option>
                </select>
              </div>
            </div>
          </form>
        </div>
      </div>

      <div class="grid-2">
        <div class="card"><div class="card-body" id="predictorResult">
          <div class="placeholder" style="min-height:120px;">
            <div><span class="badge neutral">En attente</span><p style="margin-top:10px;">Soumettez un scénario pour voir la prédiction.</p></div>
          </div>
        </div></div>
        <div class="card"><div class="card-body">
          <h3 class="card-title">Historique</h3>
          <div id="predictionHistory" class="stack" style="margin-top:14px;"></div>
        </div></div>
      </div>
    </div>
  `;
}

function fillForm(form, values) {
  Object.entries(values).forEach(([key, value]) => {
    const field = form.querySelector(`[name="${key}"]`);
    if (!field) return;
    field.value = value;
  });
}

export async function initPredictor(container) {
  renderForm(container);
  const form = container.querySelector('#predictorForm');
  const resultContainer = container.querySelector('#predictorResult');
  const historyContainer = container.querySelector('#predictionHistory');
  const predictButton = container.querySelector('[data-action="predict"]');
  const resetButton = container.querySelector('[data-action="reset"]');
  const modelSummaryCards = container.querySelector('#modelSummaryCards');
  let modelMetrics = null;

  try {
    modelMetrics = await getModelMetrics();
    renderModelSummary(modelSummaryCards, modelMetrics);
  } catch {
    modelSummaryCards.innerHTML = `<div class="bi-note-card danger"><div class="badge danger">Métriques indisponibles</div></div>`;
  }

  renderHistory(historyContainer);

  async function handleSubmit() {
    if (!form.reportValidity()) return;

    const values = Object.fromEntries(new FormData(form).entries());
    const payload = {
      distance: Number(values.distance),
      duration: Number(values.duration),
      soc_start: Number(values.soc_start),
      ambient_temp: Number(values.ambient_temp),
      cabin_temp: Number(values.cabin_temp || 22),
      drive_style: values.drive_style,
      terrain: values.terrain,
    };

    renderLoading(resultContainer);
    predictButton.disabled = true;

    try {
      const classifierPromise = predictScenario(payload);
      const regressionPromise = modelMetrics?.regression_model?.available
        ? predictRegression(payload).catch(() => null)
        : Promise.resolve(null);
      const [prediction, regression] = await Promise.all([classifierPromise, regressionPromise]);

      renderResult(resultContainer, prediction, payload, regression);

      saveHistory({
        label: `${formatNumber(payload.distance, 0)} km · ${payload.drive_style} · ${payload.ambient_temp}°C`,
        prediction: prediction.prediction,
        scenario: prediction.scenario_summary,
        estimated_range: `${formatNumber(prediction.estimated_range_km, 1)} km`,
        confidence: formatPercent(prediction.confidence * 100, 0),
        margin: formatRelativeMargin(prediction.estimated_range_km - payload.distance),
      });
      renderHistory(historyContainer);
    } catch (error) {
      resultContainer.innerHTML = `
        <div class="placeholder">
          <div><div class="badge danger">Erreur</div><p>${escapeHtml(error.message || 'Prédiction impossible.')}</p></div>
        </div>
      `;
    } finally {
      predictButton.disabled = false;
    }
  }

  predictButton?.addEventListener('click', handleSubmit);
  form.addEventListener('submit', (e) => { e.preventDefault(); handleSubmit(); });
  resetButton?.addEventListener('click', () => {
    fillForm(form, DEMO_SCENARIOS[0].values);
  });

  container.querySelectorAll('[data-demo-scenario]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const scenario = DEMO_SCENARIOS.find((s) => s.id === btn.dataset.demoScenario);
      if (scenario) fillForm(form, scenario.values);
    });
  });
}
