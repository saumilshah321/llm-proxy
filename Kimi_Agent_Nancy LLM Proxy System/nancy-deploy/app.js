// Nancy Dashboard - Vanilla JS

const API_BASE = '';
let usageChart = null;

const PROVIDER_META = {
  chatgpt: { color: '#10a37f', label: 'GPT' },
  deepseek: { color: '#4f6ef7', label: 'DS' },
  kimi: { color: '#e66e42', label: 'KM' },
  qwen: { color: '#615ced', label: 'QW' },
  zai: { color: '#00b4ff', label: 'ZA' },
  nvidia_nim: { color: '#76b900', label: 'NV' },
  groq: { color: '#f55036', label: 'GQ' },
  gemini: { color: '#8e75b7', label: 'GM' },
  together: { color: '#0066ff', label: 'TG' },
  openrouter: { color: '#ef4444', label: 'OR' },
};

const ENDPOINTS = [
  { method: 'POST', path: '/v1/chat/completions', desc: 'OpenAI-compatible chat', color: 'bg-blue-500/20 text-blue-400',
    example: `curl -X POST http://localhost:7860/v1/chat/completions \\\n  -H "Content-Type: application/json" \\\n  -d '{"model":"gpt-4o","messages":[{"role":"user","content":"Hello!"}]}'` },
  { method: 'POST', path: '/v1/prometheus', desc: 'Multi-agent reasoning', color: 'bg-purple-500/20 text-purple-400',
    example: `curl -X POST http://localhost:7860/v1/prometheus \\\n  -H "Content-Type: application/json" \\\n  -d '{"task":"Design algorithm","enable_debate":true}'` },
  { method: 'POST', path: '/admin/sessions', desc: 'Upload session token', color: 'bg-green-500/20 text-green-400',
    example: `curl -X POST http://localhost:7860/admin/sessions \\\n  -H "Content-Type: application/json" \\\n  -d '{"provider":"chatgpt","token":"eyJ..."}'` },
  { method: 'GET', path: '/health', desc: 'Health + pool status', color: 'bg-yellow-500/20 text-yellow-400',
    example: `curl http://localhost:7860/health` },
];

// ── Stats ──────────────────────────────────────────────────────────────────

function renderStats(poolStatus, summary) {
  const grid = document.getElementById('statsGrid');
  const active = summary.active_tokens || 0;
  const total = summary.total_tokens || 0;
  const providers = summary.total_providers || 0;
  const dead = Object.values(poolStatus).reduce((a, s) => a + (s.dead || 0), 0);

  const cards = [
    { label: 'Active Providers', value: `${active}/${providers}`, icon: 'zap', color: 'text-green-400', bg: 'bg-green-500/10' },
    { label: 'Total Tokens', value: total.toString(), icon: 'layers', color: 'text-nancy-400', bg: 'bg-nancy-500/10' },
    { label: 'Healthy Tokens', value: active.toString(), icon: 'shield', color: 'text-blue-400', bg: 'bg-blue-500/10' },
    { label: 'Dead Tokens', value: dead.toString(), icon: 'alert-triangle', color: 'text-red-400', bg: 'bg-red-500/10' },
  ];

  grid.innerHTML = cards.map(c => `
    <div class="card card-hover">
      <div class="flex items-start justify-between">
        <div>
          <p class="text-xs text-gray-500 uppercase tracking-wider">${c.label}</p>
          <p class="text-2xl font-bold text-white mt-1">${c.value}</p>
        </div>
        <div class="p-2 rounded-lg ${c.bg}">
          <i data-lucide="${c.icon}" class="w-5 h-5 ${c.color}"></i>
        </div>
      </div>
    </div>
  `).join('');
}

// ── Providers ──────────────────────────────────────────────────────────────

function renderProviders(poolStatus) {
  const grid = document.getElementById('providerGrid');
  document.getElementById('providerCount').textContent = `${Object.keys(poolStatus).length} providers`;

  grid.innerHTML = Object.entries(poolStatus).map(([name, status]) => {
    const meta = PROVIDER_META[name] || { color: '#667eea', label: '??' };
    const health = status.active > 0 ? 'active' : status.total > 0 ? 'warning' : 'error';

    return `
      <div class="bg-dark-900 rounded-lg border border-dark-700 p-3">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-3">
            <div class="provider-meta" style="background: ${meta.color}30; color: ${meta.color}">${meta.label}</div>
            <div>
              <p class="text-sm font-medium text-white capitalize">${name.replace('_', ' ')}</p>
              <div class="flex gap-2 mt-0.5">
                <span class="text-[10px] text-green-400">A:${status.active}</span>
                <span class="text-[10px] text-yellow-400">E:${status.exhausted}</span>
                <span class="text-[10px] text-red-400">D:${status.dead}</span>
              </div>
            </div>
          </div>
          <div class="flex items-center gap-1.5">
            <div class="status-dot ${health}"></div>
            <span class="text-xs text-gray-400">${status.total_uses || 0} uses</span>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

// ── Chart ──────────────────────────────────────────────────────────────────

function renderChart(poolStatus) {
  const ctx = document.getElementById('usageChart').getContext('2d');
  const data = Object.entries(poolStatus).map(([name, s]) => ({
    label: name.replace('_', ' ').toUpperCase(),
    value: s.total_uses || 0,
  }));

  if (usageChart) usageChart.destroy();

  usageChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: data.map(d => d.label),
      datasets: [{
        label: 'Uses',
        data: data.map(d => d.value),
        backgroundColor: ['#667eea', '#10a37f', '#4f6ef7', '#e66e42', '#615ced', '#76b900'],
        borderRadius: 4,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: {
          ticks: { color: '#666', font: { size: 10 } },
          grid: { color: '#1e1e2e' },
          border: { color: '#1e1e2e' },
        },
        y: {
          ticks: { color: '#666', font: { size: 10 } },
          grid: { color: '#1e1e2e' },
          border: { color: '#1e1e2e' },
        },
      },
    },
  });
}

// ── Endpoints ──────────────────────────────────────────────────────────────

function renderEndpoints() {
  const list = document.getElementById('endpointsList');
  list.innerHTML = ENDPOINTS.map((ep, i) => `
    <div class="bg-dark-900 rounded-lg border border-dark-700 overflow-hidden">
      <div class="flex items-center justify-between p-3 cursor-pointer hover:bg-dark-800" onclick="toggleEndpoint(${i})">
        <div class="flex items-center gap-3">
          <span class="text-xs font-bold px-2 py-0.5 rounded ${ep.color}">${ep.method}</span>
          <span class="text-sm font-mono text-gray-300">${ep.path}</span>
        </div>
        <i data-lucide="chevron-down" class="w-4 h-4 text-gray-500" id="ep-icon-${i}"></i>
      </div>
      <p class="px-3 pb-2 text-xs text-gray-500">${ep.desc}</p>
      <div id="ep-code-${i}" class="hidden px-3 pb-3">
        <pre class="code-block">${ep.example}</pre>
      </div>
    </div>
  `).join('');
}

function toggleEndpoint(i) {
  const code = document.getElementById(`ep-code-${i}`);
  const icon = document.getElementById(`ep-icon-${i}`);
  code.classList.toggle('hidden');
  icon.style.transform = code.classList.contains('hidden') ? '' : 'rotate(180deg)';
}

// ── Chat ───────────────────────────────────────────────────────────────────

let chatHistory = [];
let isStreaming = false;

document.getElementById('chatForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const input = document.getElementById('chatInput');
  const btn = document.getElementById('sendBtn');
  const msg = input.value.trim();
  if (!msg || isStreaming) return;

  input.value = '';
  isStreaming = true;
  btn.disabled = true;
  btn.innerHTML = '<div class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>';

  const area = document.getElementById('chatArea');
  // Remove empty state
  if (area.children.length === 1 && area.children[0].classList.contains('text-gray-600')) {
    area.innerHTML = '';
  }

  // User msg
  area.innerHTML += `<div class="flex justify-end"><div class="chat-msg-user">${escapeHtml(msg)}</div></div>`;
  area.scrollTop = area.scrollHeight;

  // Bot placeholder
  const botId = 'bot-' + Date.now();
  area.innerHTML += `
    <div class="flex gap-2" id="${botId}">
      <div class="w-7 h-7 rounded-lg bg-nancy-500/20 flex items-center justify-center flex-shrink-0">
        <i data-lucide="bot" class="w-4 h-4 text-nancy-400"></i>
      </div>
      <div class="chat-msg-bot" id="${botId}-text"><span class="animate-pulse">...</span></div>
    </div>`;
  area.scrollTop = area.scrollHeight;

  try {
    const model = document.getElementById('modelSelect').value;
    const res = await fetch(`${API_BASE}/v1/chat/completions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model, messages: [{ role: 'user', content: msg }], stream: true }),
    });

    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.error?.message || `HTTP ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let fullText = '';
    const textEl = document.getElementById(`${botId}-text`);

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') continue;
          try {
            const parsed = JSON.parse(data);
            const content = parsed.choices?.[0]?.delta?.content;
            if (content) {
              fullText += content;
              textEl.innerHTML = escapeHtml(fullText) + '<span class="inline-block w-1 h-4 bg-nancy-400 ml-0.5 animate-pulse align-middle"></span>';
              area.scrollTop = area.scrollHeight;
            }
          } catch {}
        }
      }
    }

    textEl.textContent = fullText || '(no response)';
  } catch (err) {
    document.getElementById(`${botId}-text`).innerHTML = `<span class="text-red-400">Error: ${escapeHtml(err.message)}</span>`;
  }

  isStreaming = false;
  btn.disabled = false;
  btn.innerHTML = '<i data-lucide="send" class="w-4 h-4"></i>';
  lucide.createIcons();
  area.scrollTop = area.scrollHeight;
});

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// ── Health ─────────────────────────────────────────────────────────────────

function formatUptime(seconds) {
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  return h > 0 ? `${h}h ${m}m` : `${m}m`;
}

async function fetchHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    document.getElementById('version').textContent = 'v' + data.version;
    document.getElementById('footerVersion').textContent = 'v' + data.version;
    document.getElementById('uptime').textContent = formatUptime(data.uptime);
    document.getElementById('healthDot').className = 'status-dot ' + (data.status === 'healthy' ? 'active' : 'warning');

    const poolStatus = data.pool_status?.providers || {};
    const summary = data.pool_status?.summary || {};

    renderStats(poolStatus, summary);
    renderProviders(poolStatus);
    renderChart(poolStatus);
    lucide.createIcons();
  } catch (err) {
    console.error('Health fetch failed:', err);
    document.getElementById('healthDot').className = 'status-dot error';
  }
}

// ── Init ───────────────────────────────────────────────────────────────────

renderEndpoints();
fetchHealth();
setInterval(fetchHealth, 10000);

// Re-init icons after dynamic content
setTimeout(() => lucide.createIcons(), 100);
window.toggleEndpoint = toggleEndpoint;