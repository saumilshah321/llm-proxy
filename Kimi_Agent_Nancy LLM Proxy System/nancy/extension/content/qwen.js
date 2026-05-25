/**
 * Nancy - Qwen (Alibaba) Token Extractor (Content Script)
 */

(function() {
  'use strict';
  
  console.log('[Nancy] Qwen content script loaded');
  
  function extractToken() {
    console.log('[Nancy] Attempting Qwen token extraction...');
    
    // ── Method 1: token cookie (JWT) ────────────────────────────────────────
    
    const cookies = document.cookie;
    const tokenMatch = cookies.match(/token=([^;]+)/);
    if (tokenMatch) {
      const jwt = decodeURIComponent(tokenMatch[1]);
      if (jwt.startsWith('eyJ')) {
        console.log('[Nancy] Qwen JWT from token cookie');
        sendToken(jwt, 'cookie_token');
        return true;
      }
    }
    
    // ── Method 2: localStorage ──────────────────────────────────────────────
    
    const keys = ['token', 'qwen_token', 'auth_token', 'access_token', 'user_info'];
    for (const key of keys) {
      try {
        const value = localStorage.getItem(key);
        if (value && value.startsWith('eyJ')) {
          console.log(`[Nancy] Qwen JWT from localStorage.${key}`);
          sendToken(value, 'localStorage');
          return true;
        }
      } catch (e) {}
    }
    
    // ── Method 3: Override fetch ────────────────────────────────────────────
    
    if (!window._nancyQwenFetchOverridden) {
      window._nancyQwenFetchOverridden = true;
      const originalFetch = window.fetch;
      window.fetch = async function(...args) {
        const [url, options] = args;
        if (options && options.headers) {
          const auth = options.headers['Authorization'] || options.headers['authorization'];
          if (auth && auth.includes('Bearer')) {
            const token = auth.replace('Bearer ', '');
            console.log('[Nancy] Qwen Bearer intercepted from fetch');
            sendToken(token, 'fetch_intercept');
          }
        }
        return originalFetch.apply(this, args);
      };
    }
    
    console.log('[Nancy] Qwen token not found yet. Monitoring fetch...');
    return false;
  }
  
  function sendToken(token, method) {
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'qwen',
        token: token,
        tokenType: 'session_token',
        cookie: document.cookie,
        method: method,
        extractedAt: Date.now(),
      }
    });
  }
  
  extractToken();
  setInterval(extractToken, 60000);
  
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'EXTRACT_TOKEN') {
      sendResponse({ found: extractToken(), provider: 'qwen' });
    }
    return true;
  });
  
})();