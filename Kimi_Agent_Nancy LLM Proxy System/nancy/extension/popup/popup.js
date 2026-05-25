/**
 * Nancy - Popup UI Logic
 * Shows token status, provider health, and controls
 */

// ── Providers Config ────────────────────────────────────────────────────────

const PROVIDERS = [
  { id: 'chatgpt', name: 'ChatGPT', url: 'chatgpt.com' },
  { id: 'deepseek', name: 'DeepSeek', url: 'chat.deepseek.com' },
  { id: 'kimi', name: 'Kimi', url: 'kimi.com' },
  { id: 'qwen', name: 'Qwen', url: 'chat.qwen.ai' },
  { id: 'zai', name: 'Z.ai', url: 'chat.z.ai' },
  { id: 'nvidia_nim', name: 'NVIDIA NIM', url: 'nvidia.com' },
];

// ── UI Update Functions ─────────────────────────────────────────────────────

function updateStats(active, total, uses) {
  document.getElementById('activeTokens').textContent = active;
  document.getElementById('totalTokens').textContent = total;
  document.getElementById('totalUses').textContent = uses;
}

function updateProviderList(tokens) {
  const list = document.getElementById('providerList');
  list.innerHTML = '';
  
  PROVIDERS.forEach(provider => {
    const token = tokens[provider.id];
    const hasToken = token && token.token;
    
    const item = document.createElement('div');
    item.className = 'provider-item';
    item.innerHTML = `
      <span class="provider-name">${provider.name}</span>
      <div class="provider-status">
        <span class="status-dot ${hasToken ? 'active' : 'inactive'}"></span>
        <span>${hasToken ? 'Active' : 'No Token'}</span>
      </div>
    `;
    list.appendChild(item);
  });
}

function updateHealth(status) {
  const dot = document.getElementById('healthDot');
  const text = document.getElementById('healthText');
  
  dot.className = 'status-dot';
  text.className = 'health-status';
  
  if (status === 'healthy') {
    dot.classList.add('active');
    text.classList.add('healthy');
    text.textContent = 'Nancy Server Online';
  } else if (status === 'degraded') {
    dot.classList.add('pending');
    text.classList.add('degraded');
    text.textContent = 'Limited Availability';
  } else {
    dot.classList.add('inactive');
    text.classList.add('down');
    text.textContent = 'Server Offline';
  }
}

function addLog(message) {
  const logArea = document.getElementById('logArea');
  const entry = document.createElement('div');
  entry.className = 'log-entry';
  const time = new Date().toLocaleTimeString();
  entry.textContent = `[${time}] ${message}`;
  logArea.insertBefore(entry, logArea.firstChild);
  
  // Keep only last 20 entries
  while (logArea.children.length > 20) {
    logArea.removeChild(logArea.lastChild);
  }
}

// ── Data Loading ────────────────────────────────────────────────────────────

async function loadTokens() {
  try {
    const tokens = await chrome.runtime.sendMessage({ type: 'GET_ALL_TOKENS' });
    const activeCount = Object.values(tokens).filter(t => t.token).length;
    updateStats(activeCount, Object.keys(tokens).length, 0);
    updateProviderList(tokens);
  } catch (e) {
    addLog('Error loading tokens: ' + e.message);
  }
}

async function checkHealth() {
  try {
    const result = await chrome.runtime.sendMessage({ type: 'HEALTH_CHECK' });
    if (result.healthy) {
      updateHealth('healthy');
      addLog(`Server healthy - ${result.data.pool_status.summary.active_tokens} active tokens`);
    } else {
      updateHealth('down');
      addLog('Server health check failed');
    }
  } catch (e) {
    updateHealth('down');
    addLog('Health check error: ' + e.message);
  }
}

// ── Event Listeners ─────────────────────────────────────────────────────────

document.getElementById('saveUrl').addEventListener('click', async () => {
  const url = document.getElementById('serverUrl').value;
  try {
    await chrome.runtime.sendMessage({ type: 'SET_SERVER_URL', url });
    addLog(`Server URL set to: ${url}`);
  } catch (e) {
    addLog('Error saving URL: ' + e.message);
  }
});

document.getElementById('extractAll').addEventListener('click', async () => {
  addLog('Extracting tokens from all tabs...');
  
  // Query all tabs and request extraction
  const tabs = await chrome.tabs.query({});
  for (const tab of tabs) {
    if (tab.url) {
      const provider = PROVIDERS.find(p => tab.url.includes(p.url));
      if (provider) {
        try {
          await chrome.tabs.sendMessage(tab.id, { type: 'EXTRACT_TOKEN' });
          addLog(`Extract requested: ${provider.name}`);
        } catch (e) {
          addLog(`Failed: ${provider.name} (not loaded)`);
        }
      }
    }
  }
});

document.getElementById('checkHealth').addEventListener('click', checkHealth);

// ── Init ────────────────────────────────────────────────────────────────────

// Load server URL
chrome.runtime.sendMessage({ type: 'GET_SERVER_URL' }, (result) => {
  if (result && result.url) {
    document.getElementById('serverUrl').value = result.url;
  }
});

// Initial load
loadTokens();
checkHealth();

// Periodic refresh
setInterval(loadTokens, 10000);
setInterval(checkHealth, 30000);

addLog('Nancy popup initialized');