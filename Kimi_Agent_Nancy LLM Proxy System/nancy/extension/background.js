/**
 * Nancy - Background Service Worker (MV3)
 * FLR14: Uses chrome.storage.local (not localStorage in SW)
 * FLR15: Intercepts fetch('/api/auth/session') response
 * FLR19: POSTs to Nancy server with CORS handling
 */

// ── Configuration ──────────────────────────────────────────────────────────

const DEFAULT_SERVER_URL = 'http://localhost:8000';
let SERVER_URL = DEFAULT_SERVER_URL;

// Load server URL from storage
chrome.storage.local.get(['nancy_server_url'], (result) => {
  if (result.nancy_server_url) {
    SERVER_URL = result.nancy_server_url;
  }
});

// ── Token Storage (FLR14) ─────────────────────────────────────────────────

class TokenStore {
  static async getTokens() {
    return new Promise((resolve) => {
      chrome.storage.local.get(['nancy_tokens'], (result) => {
        resolve(result.nancy_tokens || {});
      });
    });
  }

  static async setToken(provider, tokenData) {
    const tokens = await this.getTokens();
    tokens[provider] = {
      ...tokenData,
      extracted_at: Date.now(),
    };
    return new Promise((resolve) => {
      chrome.storage.local.set({ nancy_tokens: tokens }, resolve);
    });
  }

  static async getToken(provider) {
    const tokens = await this.getTokens();
    return tokens[provider] || null;
  }
}

// ── Server Communication (FLR19) ──────────────────────────────────────────

async function uploadToken(provider, token, tokenType = 'session_token', cookie = null) {
  try {
    const url = `${SERVER_URL}/admin/sessions`;
    const body = {
      provider,
      token,
      token_type: tokenType,
      cookie,
    };

    const response = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Origin': chrome.runtime.getURL(''),
      },
      body: JSON.stringify(body),
    });

    if (response.ok) {
      const data = await response.json();
      console.log(`[Nancy] Uploaded ${provider} token:`, data.slot_id);
      
      // Store locally
      await TokenStore.setToken(provider, { token, cookie, slot_id: data.slot_id });
      
      // Notify
      chrome.notifications.create({
        type: 'basic',
        iconUrl: 'icons/icon48.png',
        title: 'Nancy Token Harvested',
        message: `${provider} token uploaded successfully`,
      });
      
      return data;
    } else {
      console.error(`[Nancy] Upload failed:`, response.status, await response.text());
    }
  } catch (error) {
    console.error(`[Nancy] Upload error:`, error);
  }
}

// ── Message Handler ─────────────────────────────────────────────────────────

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  console.log('[Nancy] Background received:', message.type);

  switch (message.type) {
    case 'TOKEN_EXTRACTED':
      // Content script found a token
      const { provider, token, tokenType, cookie } = message.data;
      uploadToken(provider, token, tokenType, cookie).then(sendResponse);
      return true; // Async response

    case 'GET_SERVER_URL':
      chrome.storage.local.get(['nancy_server_url'], (result) => {
        sendResponse({ url: result.nancy_server_url || DEFAULT_SERVER_URL });
      });
      return true;

    case 'SET_SERVER_URL':
      SERVER_URL = message.url;
      chrome.storage.local.set({ nancy_server_url: message.url }, () => {
        sendResponse({ success: true });
      });
      return true;

    case 'GET_ALL_TOKENS':
      TokenStore.getTokens().then(sendResponse);
      return true;

    case 'HEALTH_CHECK':
      fetch(`${SERVER_URL}/health`)
        .then(r => r.json())
        .then(data => sendResponse({ healthy: true, data }))
        .catch(err => sendResponse({ healthy: false, error: err.message }));
      return true;

    default:
      sendResponse({ error: 'Unknown message type' });
  }
});

// ── Periodic Token Refresh ──────────────────────────────────────────────────

// Upload tokens every 30 minutes
chrome.alarms.create('tokenRefresh', { periodInMinutes: 30 });

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === 'tokenRefresh') {
    console.log('[Nancy] Periodic token refresh');
    
    // Re-extract from all open tabs
    const tabs = await chrome.tabs.query({});
    for (const tab of tabs) {
      if (tab.url) {
        const provider = getProviderFromUrl(tab.url);
        if (provider) {
          // Inject extraction script
          chrome.tabs.sendMessage(tab.id, { type: 'EXTRACT_TOKEN' }, (response) => {
            if (chrome.runtime.lastError) {
              // Content script not loaded, try to inject
              chrome.scripting.executeScript({
                target: { tabId: tab.id },
                files: [`content/${provider}.js`],
              });
            }
          });
        }
      }
    }
  }
});

// ── URL Matcher ─────────────────────────────────────────────────────────────

function getProviderFromUrl(url) {
  if (url.includes('chatgpt.com')) return 'chatgpt';
  if (url.includes('chat.deepseek.com')) return 'deepseek';
  if (url.includes('kimi.com')) return 'kimi';
  if (url.includes('chat.qwen.ai')) return 'qwen';
  if (url.includes('chat.z.ai')) return 'zai';
  if (url.includes('nvidia.com')) return 'nvidia_nim';
  return null;
}

// ── Navigation Listener ─────────────────────────────────────────────────────

chrome.webNavigation.onCompleted.addListener((details) => {
  const provider = getProviderFromUrl(details.url);
  if (provider) {
    console.log(`[Nancy] Detected ${provider} page`);
    // Wait a bit for page to fully load, then extract
    setTimeout(() => {
      chrome.tabs.sendMessage(details.tabId, { type: 'EXTRACT_TOKEN' }, (response) => {
        if (chrome.runtime.lastError) {
          console.log(`[Nancy] Content script not ready for ${provider}`);
        }
      });
    }, 3000);
  }
}, { url: [
  { hostContains: 'chatgpt.com' },
  { hostContains: 'deepseek.com' },
  { hostContains: 'kimi.com' },
  { hostContains: 'qwen.ai' },
  { hostContains: 'z.ai' },
  { hostContains: 'nvidia.com' },
]});

console.log('[Nancy] Background service worker initialized');