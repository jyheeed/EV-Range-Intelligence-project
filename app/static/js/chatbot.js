import { sendChatMessage } from './api.js';
import { escapeHtml, formatTime, readJSON, writeJSON, STORAGE_KEYS } from './utils.js';

const DEFAULT_PROMPTS = [
  '❄️ Je dois faire 45 km autoroute, il fait -5°C, j\'ai 60% de batterie.',
  '☀️ Can I drive 80 km city at 22°C with 75% battery?',
  '⛰️ Je veux aller en montagne, 60 km, -2°C, batterie à 70%.',
  '🌤️ Highway trip 50 km, 10°C, 65% battery, mixed terrain.',
];

function emptyContext() {
  return {
    distance: null,
    duration: null,
    soc_start: null,
    ambient_temp: null,
    cabin_temp: null,
    drive_style: null,
    terrain: null,
  };
}

function generateConversationId() {
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }
  return `session-${Date.now()}`;
}

function readConversationId() {
  const stored = readJSON(STORAGE_KEYS.conversationId, null);
  if (stored) return stored;
  const generated = generateConversationId();
  writeJSON(STORAGE_KEYS.conversationId, generated);
  return generated;
}

function mergeContext(existing, extracted) {
  return { ...existing, ...extracted };
}

function renderContext(context) {
  return Object.entries(context).map(([key, value]) => `
    <div class="context-item">
      <div class="label">${escapeHtml(key)}</div>
      <div class="value">${value === null || value === undefined || value === '' ? '--' : escapeHtml(value)}</div>
    </div>
  `).join('');
}

function renderMessages(messages) {
  return messages.map((message) => `
    <article class="chat-message ${escapeHtml(message.role)}">
      <div class="chat-meta">
        <div class="chat-author">${escapeHtml(message.role === 'user' ? 'You' : message.role === 'assistant' ? 'Assistant' : 'System')}</div>
        <div class="chat-time">${escapeHtml(formatTime(message.timestamp))}</div>
        ${message.status ? `<span class="badge ${message.statusClass || 'neutral'}">${escapeHtml(message.status)}</span>` : ''}
      </div>
      <div class="chat-bubble">${escapeHtml(message.content)}</div>
      ${message.detail ? `<div class="card-soft" style="margin-top:10px;">${message.detail}</div>` : ''}
    </article>
  `).join('');
}

function buildDetail(data) {
  if (!data?.prediction) return '';
  const prediction = data.prediction;
  return `
    <div class="metric-row">
      <div class="metric"><div class="label">Range</div><div class="value">${escapeHtml(prediction.estimated_range_km)} km</div></div>
      <div class="metric"><div class="label">Confidence</div><div class="value">${Math.round((prediction.confidence || 0) * 100)}%</div></div>
      <div class="metric"><div class="label">Climate load</div><div class="value">${escapeHtml(prediction.climate_load_kw)} kW</div></div>
    </div>
    <div style="margin-top:12px;">
      <div class="badge neutral">${escapeHtml(prediction.prediction)}</div>
      <div class="footer-note" style="margin-top:10px;">${escapeHtml((prediction.notes || []).join(' | '))}</div>
    </div>
  `;
}

export function initChatbot(container) {
  const savedMessages = readJSON(STORAGE_KEYS.chatMessages, []);
  const savedContext = readJSON(STORAGE_KEYS.chatContext, emptyContext());
  const conversationId = readConversationId();
  let context = savedContext || emptyContext();
  let messages = savedMessages.length ? savedMessages : [{
    role: 'system',
    content: 'The assistant can ask clarifying questions and keep context between turns.',
    timestamp: Date.now(),
  }];

  container.innerHTML = `
    <div class="chat-layout">
      <div class="card">
        <div class="card-body stack">
          <div class="section-head">
            <div>
              <h2>Assistant de trajet</h2>
              <p>Décrivez votre trajet en français ou en anglais. L'assistant extrait les paramètres et prédit votre autonomie automatiquement.</p>
            </div>
          </div>
          <div class="quick-prompts">
            ${DEFAULT_PROMPTS.map((prompt) => `<button type="button" class="prompt-chip" data-prompt="${escapeHtml(prompt)}">${escapeHtml(prompt)}</button>`).join('')}
          </div>
          <div id="chatList" class="chat-list"></div>
          <div class="chat-input-row">
            <input id="chatInput" type="text" placeholder="Décrivez votre trajet… (français ou anglais)" />
            <button class="btn-primary" id="sendChat">Envoyer</button>
          </div>
        </div>
      </div>
      <div class="stack">
        <div class="card"><div class="card-body"><h3 class="card-title">Conversation context</h3><div id="contextGrid" class="context-grid" style="margin-top:14px;"></div></div></div>
        <div class="card"><div class="card-body"><h3 class="card-title">How it works</h3><p class="footer-note">The assistant preserves extracted values locally, then sends the merged context back to <strong>/api/v1/chat</strong> on the next message. No external LLM key is required.</p></div></div>
      </div>
    </div>
  `;

  const chatList = container.querySelector('#chatList');
  const chatInput = container.querySelector('#chatInput');
  const sendButton = container.querySelector('#sendChat');
  const contextGrid = container.querySelector('#contextGrid');

  function syncState() {
    writeJSON(STORAGE_KEYS.chatMessages, messages.slice(-100));
    writeJSON(STORAGE_KEYS.chatContext, context);
    chatList.innerHTML = renderMessages(messages);
    contextGrid.innerHTML = renderContext(context);
    chatList.scrollTop = chatList.scrollHeight;
  }

  async function submitMessage(value) {
    const trimmed = value.trim();
    if (!trimmed) return;

    messages = [...messages, { role: 'user', content: trimmed, timestamp: Date.now() }];
    syncState();
    chatInput.value = '';

    const thinkingIndex = messages.push({ role: 'assistant', content: 'Analyzing trip...', timestamp: Date.now(), status: 'working', statusClass: 'neutral' }) - 1;
    syncState();

    try {
      const response = await sendChatMessage(trimmed, context, conversationId);
      context = mergeContext(context, response.extracted_params || {});
      const statusClass = response.status === 'prediction_ready' ? 'success' : response.status === 'needs_clarification' ? 'warning' : 'danger';
      messages[thinkingIndex] = {
        role: 'assistant',
        content: response.reply,
        timestamp: Date.now(),
        status: response.status,
        statusClass,
        detail: buildDetail(response),
      };
      if (response.clarifying_question) {
        messages.push({ role: 'system', content: `Clarification needed: ${response.clarifying_question}`, timestamp: Date.now(), status: 'clarification', statusClass: 'warning' });
      }
    } catch (error) {
      messages[thinkingIndex] = {
        role: 'assistant',
        content: error.message || 'Unable to reach the assistant endpoint.',
        timestamp: Date.now(),
        status: 'error',
        statusClass: 'danger',
      };
    }

    syncState();
  }

  container.querySelectorAll('.prompt-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      chatInput.value = chip.dataset.prompt || '';
      chatInput.focus();
    });
  });

  sendButton.addEventListener('click', () => submitMessage(chatInput.value));
  chatInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      submitMessage(chatInput.value);
    }
  });

  syncState();
}
