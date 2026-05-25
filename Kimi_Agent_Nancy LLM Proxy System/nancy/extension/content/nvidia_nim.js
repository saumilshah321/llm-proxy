/**
 * Nancy - NVIDIA NIM Token Extractor (Content Script)
 * FLR16: Fall back to network request interception
 */

(function() {
  'use strict';
  
  console.log('[Nancy] NVIDIA NIM content script loaded');
  
  function extractToken() {
    console.log('[Nancy] Attempting NVIDIA NIM token extraction...');
    
    // ── Method 1: localStorage nvapi key ────────────────────────────────────
    
    const keys = ['nvapi_key', 'nvidia_token', 'nim_token', 'api_key', 'token'];
    for (const key of keys) {
      try {
        const value = localStorage.getItem(key);
        if (value && value.startsWith('nvapi-')) {
          console.log(`[Nancy] NVIDIA API key from localStorage.${key}`);
          sendToken(value, 'localStorage_nvapi');
          return true;
        }
      } catch (e) {}
    }
    
    // ── Method 2: sessionStorage ────────────────────────────────────────────
    
    for (const key of keys) {
      try {
        const value = sessionStorage.getItem(key);
        if (value && value.startsWith('nvapi-')) {
          console.log(`[Nancy] NVIDIA API key from sessionStorage.${key}`);
          sendToken(value, 'sessionStorage');
          return true;
        }
      } catch (e) {}
    }
    
    // ── Method 3: Override fetch to capture x-api-key or Authorization ──────
    
    if (!window._nancyNvidiaFetchOverridden) {
      window._nancyNvidiaFetchOverridden = true;
      const originalFetch = window.fetch;
      window.fetch = async function(...args) {
        const [url, options] = args;
        if (options && options.headers) {
          // Check Authorization header
          const auth = options.headers['Authorization'] || options.headers['authorization'];
          if (auth) {
            const token = auth.replace('Bearer ', '').trim();
            if (token) {
              console.log('[Nancy] NVIDIA token intercepted from fetch (Authorization)');
              sendToken(token, 'fetch_auth');
            }
          }
          // Check x-api-key header
          const apiKey = options.headers['x-api-key'] || options.headers['X-Api-Key'];
          if (apiKey) {
            console.log('[Nancy] NVIDIA API key intercepted from fetch (x-api-key)');
            sendToken(apiKey, 'fetch_x_api_key');
          }
        }
        return originalFetch.apply(this, args);
      };
    }
    
    // ── Method 4: Override XMLHttpRequest ───────────────────────────────────
    
    if (!window._nancyNvidiaXHROverridden) {
      window._nancyNvidiaXHROverridden = true;
      const originalOpen = XMLHttpRequest.prototype.open;
      const originalSetHeader = XMLHttpRequest.prototype.setRequestHeader;
      
      XMLHttpRequest.prototype.setRequestHeader = function(header, value) {
        if (header.toLowerCase() === 'authorization' && value.includes('Bearer')) {
          const token = value.replace('Bearer ', '').trim();
          console.log('[Nancy] NVIDIA token from XHR Authorization');
          sendToken(token, 'xhr_auth');
        }
        if (header.toLowerCase() === 'x-api-key') {
          console.log('[Nancy] NVIDIA API key from XHR x-api-key');
          sendToken(value, 'xhr_api_key');
        }
        return originalSetHeader.call(this, header, value);
      };
    }
    
    console.log('[Nancy] NVIDIA token not found yet. Monitoring network...');
    return false;
  }
  
  function sendToken(token, method) {
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'nvidia_nim',
        token: token,
        tokenType: 'api_key',
        method: method,
        extractedAt: Date.now(),
      }
    });
  }
  
  extractToken();
  setInterval(extractToken, 60000);
  
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'EXTRACT_TOKEN') {
      sendResponse({ found: extractToken(), provider: 'nvidia_nim' });
    }
    return true;
  });
  
})();