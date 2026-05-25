/**
 * Nancy - DeepSeek Token Extractor (Content Script)
 * FLR17: Probes multiple known keys + fallback
 */

(function() {
  'use strict';
  
  console.log('[Nancy] DeepSeek content script loaded');
  
  function extractToken() {
    console.log('[Nancy] Attempting DeepSeek token extraction...');
    
    // ── Method 1: localStorage keys ─────────────────────────────────────────
    
    const localStorageKeys = [
      'deepseek_token',
      'ds_token',
      'auth_token',
      'access_token',
      'user_info',
      'deepseek_user',
    ];
    
    for (const key of localStorageKeys) {
      try {
        const value = localStorage.getItem(key);
        if (value) {
          const parsed = JSON.parse(value);
          const token = parsed.token || parsed.accessToken || parsed.access_token || parsed;
          if (token && typeof token === 'string' && token.length > 20) {
            console.log(`[Nancy] DeepSeek token from localStorage.${key}`);
            sendToken(token, 'localStorage');
            return true;
          }
        }
      } catch (e) {
        // Not JSON, try raw value
        const value = localStorage.getItem(key);
        if (value && value.length > 20) {
          console.log(`[Nancy] DeepSeek raw token from localStorage.${key}`);
          sendToken(value, 'localStorage_raw');
          return true;
        }
      }
    }
    
    // ── Method 2: sessionStorage ────────────────────────────────────────────
    
    const sessionStorageKeys = [
      'deepseek_session',
      'ds_session',
      'session_data',
      'auth_data',
    ];
    
    for (const key of sessionStorageKeys) {
      try {
        const value = sessionStorage.getItem(key);
        if (value) {
          const parsed = JSON.parse(value);
          const token = parsed.token || parsed.session_token || parsed.ds_session_id;
          if (token) {
            console.log(`[Nancy] DeepSeek token from sessionStorage.${key}`);
            sendToken(token, 'sessionStorage');
            return true;
          }
        }
      } catch (e) {}
    }
    
    // ── Method 3: ds_session_id from cookies ────────────────────────────────
    
    const cookies = document.cookie;
    const dsSessionMatch = cookies.match(/ds_session_id=([^;]+)/);
    if (dsSessionMatch) {
      const sessionId = decodeURIComponent(dsSessionMatch[1]);
      // Also try to get Bearer token from Authorization in requests
      console.log(`[Nancy] DeepSeek ds_session_id found: ${sessionId.substring(0, 20)}...`);
      
      // The Bearer token is often in memory - try window object
      if (window.__DEEPSEEK_TOKEN__ || window.__auth_token__) {
        sendToken(window.__DEEPSEEK_TOKEN__ || window.__auth_token__, 'window_object');
        return true;
      }
      
      // Send session ID as cookie-based auth
      sendToken(sessionId, 'cookie_session', cookies);
      return true;
    }
    
    // ── Method 4: Override fetch to capture Authorization header ────────────
    
    if (!window._nancyFetchOverridden) {
      window._nancyFetchOverridden = true;
      const originalFetch = window.fetch;
      window.fetch = async function(...args) {
        const [url, options] = args;
        if (options && options.headers) {
          const auth = options.headers['Authorization'] || options.headers['authorization'];
          if (auth && auth.includes('Bearer')) {
            const token = auth.replace('Bearer ', '');
            console.log('[Nancy] DeepSeek Bearer token intercepted from fetch');
            sendToken(token, 'fetch_intercept');
          }
        }
        return originalFetch.apply(this, args);
      };
    }
    
    console.log('[Nancy] DeepSeek token not found yet. Monitoring fetch...');
    return false;
  }
  
  function sendToken(token, method, cookie = null) {
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'deepseek',
        token: token,
        tokenType: 'session_token',
        cookie: cookie,
        method: method,
        extractedAt: Date.now(),
      }
    });
  }
  
  // Extract immediately and periodically
  extractToken();
  setInterval(extractToken, 60000);
  
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'EXTRACT_TOKEN') {
      const found = extractToken();
      sendResponse({ found, provider: 'deepseek' });
    }
    return true;
  });
  
})();