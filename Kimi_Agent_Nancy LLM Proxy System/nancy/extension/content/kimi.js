/**
 * Nancy - Kimi Token Extractor (Content Script)
 * FLR18: Document key name changes across versions
 */

(function() {
  'use strict';
  
  console.log('[Nancy] Kimi content script loaded');
  
  function extractToken() {
    console.log('[Nancy] Attempting Kimi token extraction...');
    
    // ── Method 1: kimi-auth cookie (JWT) ────────────────────────────────────
    
    const cookies = document.cookie;
    const kimiAuthMatch = cookies.match(/kimi-auth=([^;]+)/);
    if (kimiAuthMatch) {
      const jwt = decodeURIComponent(kimiAuthMatch[1]);
      console.log('[Nancy] Kimi JWT from kimi-auth cookie');
      sendToken(jwt, 'cookie_kimi_auth');
      return true;
    }
    
    // ── Method 2: localStorage keys ─────────────────────────────────────────
    
    const localStorageKeys = [
      'kimi_token',
      'kimi_auth',
      'auth_token',
      'user_token',
      'access_token',
      'kimi_user',
      'token',
    ];
    
    for (const key of localStorageKeys) {
      try {
        const value = localStorage.getItem(key);
        if (value) {
          // Kimi token is a JWT (starts with eyJ)
          if (value.startsWith('eyJ')) {
            console.log(`[Nancy] Kimi JWT from localStorage.${key}`);
            sendToken(value, 'localStorage_jwt');
            return true;
          }
          // Try parsing JSON
          const parsed = JSON.parse(value);
          const token = parsed.token || parsed.accessToken || parsed.jwt;
          if (token && token.startsWith('eyJ')) {
            console.log(`[Nancy] Kimi JWT from localStorage.${key} (parsed)`);
            sendToken(token, 'localStorage_parsed');
            return true;
          }
        }
      } catch (e) {}
    }
    
    // ── Method 3: Override fetch to capture Authorization ───────────────────
    
    if (!window._nancyKimiFetchOverridden) {
      window._nancyKimiFetchOverridden = true;
      const originalFetch = window.fetch;
      window.fetch = async function(...args) {
        const [url, options] = args;
        if (options && options.headers) {
          const auth = options.headers['Authorization'] || options.headers['authorization'];
          if (auth && auth.includes('Bearer')) {
            const token = auth.replace('Bearer ', '');
            console.log('[Nancy] Kimi Bearer token intercepted from fetch');
            sendToken(token, 'fetch_intercept');
          }
        }
        return originalFetch.apply(this, args);
      };
    }
    
    // ── Method 4: Check window.__kimi or similar globals ────────────────────
    
    const globalKeys = ['__kimi', '__kimi_data', '_KIMI', 'kimiConfig', 'KIMI_USER'];
    for (const key of globalKeys) {
      if (window[key]) {
        try {
          const token = window[key].token || window[key].auth?.token || window[key].user?.token;
          if (token && token.startsWith('eyJ')) {
            console.log(`[Nancy] Kimi JWT from window.${key}`);
            sendToken(token, 'global_object');
            return true;
          }
        } catch (e) {}
      }
    }
    
    console.log('[Nancy] Kimi token not found yet. Monitoring fetch...');
    return false;
  }
  
  function sendToken(token, method) {
    // Get relevant cookies for auth context
    const cookies = document.cookie;
    const relevantCookies = cookies.split(';')
      .map(c => c.trim())
      .filter(c => c.startsWith('kimi-auth') || c.startsWith('_ga') || c.startsWith('Hm_'))
      .join('; ');
    
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'kimi',
        token: token,
        tokenType: 'session_token',
        cookie: relevantCookies,
        method: method,
        extractedAt: Date.now(),
      }
    });
  }
  
  extractToken();
  setInterval(extractToken, 60000);
  
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'EXTRACT_TOKEN') {
      const found = extractToken();
      sendResponse({ found, provider: 'kimi' });
    }
    return true;
  });
  
})();