/**
 * Nancy - Z.ai (ChatGLM) Token Extractor (Content Script)
 */

(function() {
  'use strict';
  
  console.log('[Nancy] Z.ai content script loaded');
  
  function extractToken() {
    console.log('[Nancy] Attempting Z.ai token extraction...');
    
    // ── Method 1: token cookie ──────────────────────────────────────────────
    
    const cookies = document.cookie;
    const tokenMatch = cookies.match(/token=([^;]+)/);
    if (tokenMatch) {
      const jwt = decodeURIComponent(tokenMatch[1]);
      if (jwt.startsWith('eyJ')) {
        console.log('[Nancy] Z.ai JWT from token cookie');
        sendToken(jwt, 'cookie_token');
        return true;
      }
    }
    
    // ── Method 2: localStorage ──────────────────────────────────────────────
    
    const keys = ['token', 'zai_token', 'glm_token', 'auth_token', 'user'];
    for (const key of keys) {
      try {
        const value = localStorage.getItem(key);
        if (value) {
          if (value.startsWith('eyJ')) {
            console.log(`[Nancy] Z.ai JWT from localStorage.${key}`);
            sendToken(value, 'localStorage');
            return true;
          }
          const parsed = JSON.parse(value);
          const token = parsed.token || parsed.jwt;
          if (token && token.startsWith('eyJ')) {
            console.log(`[Nancy] Z.ai JWT from localStorage.${key} parsed`);
            sendToken(token, 'localStorage_parsed');
            return true;
          }
        }
      } catch (e) {}
    }
    
    // ── Method 3: Override fetch ────────────────────────────────────────────
    
    if (!window._nancyZaiFetchOverridden) {
      window._nancyZaiFetchOverridden = true;
      const originalFetch = window.fetch;
      window.fetch = async function(...args) {
        const [url, options] = args;
        if (options && options.headers) {
          const auth = options.headers['Authorization'] || options.headers['authorization'];
          if (auth && auth.includes('Bearer')) {
            const token = auth.replace('Bearer ', '');
            console.log('[Nancy] Z.ai Bearer intercepted from fetch');
            sendToken(token, 'fetch_intercept');
          }
        }
        return originalFetch.apply(this, args);
      };
    }
    
    console.log('[Nancy] Z.ai token not found yet. Monitoring fetch...');
    return false;
  }
  
  function sendToken(token, method) {
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'zai',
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
      sendResponse({ found: extractToken(), provider: 'zai' });
    }
    return true;
  });
  
})();