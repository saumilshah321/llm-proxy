/**
 * Nancy - ChatGPT Token Extractor (Content Script)
 * FLR15: Intercepts fetch('/api/auth/session') response
 */

(function() {
  'use strict';
  
  console.log('[Nancy] ChatGPT content script loaded');
  
  // ── Method 1: Override fetch to intercept auth responses ─────────────────
  
  const originalFetch = window.fetch;
  window.fetch = async function(...args) {
    const [url, options] = args;
    
    // Intercept auth session endpoint
    if (typeof url === 'string' && url.includes('/api/auth/session')) {
      try {
        const response = await originalFetch.apply(this, args);
        
        // Clone response to read body
        const clone = response.clone();
        const data = await clone.json();
        
        if (data && data.accessToken) {
          console.log('[Nancy] ChatGPT accessToken intercepted via fetch override');
          sendToken(data.accessToken, 'bearer');
        }
        
        return response;
      } catch (e) {
        console.error('[Nancy] Error intercepting fetch:', e);
      }
    }
    
    return originalFetch.apply(this, args);
  };
  
  // ── Method 2: Read from __NEXT_DATA__ ───────────────────────────────────
  
  function extractFromNextData() {
    try {
      if (window.__NEXT_DATA__ && window.__NEXT_DATA__.props) {
        const pageProps = window.__NEXT_DATA__.props.pageProps;
        if (pageProps && pageProps.session) {
          const token = pageProps.session.accessToken || pageProps.session.user?.accessToken;
          if (token) {
            console.log('[Nancy] ChatGPT token from __NEXT_DATA__');
            sendToken(token, 'session');
            return true;
          }
        }
      }
    } catch (e) {
      console.error('[Nancy] __NEXT_DATA__ extraction failed:', e);
    }
    return false;
  }
  
  // ── Method 3: Read cookies ────────────────────────────────────────────────
  
  function extractFromCookies() {
    try {
      const cookies = document.cookie;
      const sessionMatch = cookies.match(/__Secure-next-auth\.session-token=([^;]+)/);
      if (sessionMatch) {
        const sessionToken = decodeURIComponent(sessionMatch[1]);
        // The session token IS the JWT
        if (sessionToken && sessionToken.startsWith('eyJ')) {
          console.log('[Nancy] ChatGPT session JWT from cookies');
          sendToken(sessionToken, 'session_jwt');
          return true;
        }
        // Try to get accessToken from the session endpoint
        fetch('/api/auth/session')
          .then(r => r.json())
          .then(data => {
            if (data.accessToken) {
              sendToken(data.accessToken, 'bearer');
            }
          })
          .catch(() => {});
      }
    } catch (e) {
      console.error('[Nancy] Cookie extraction failed:', e);
    }
    return false;
  }
  
  // ── Method 4: Check for oai-token in various locations ───────────────────
  
  function extractFromGlobals() {
    // Check various global objects that might contain auth info
    const globals = ['__oai', '__API_AUTH', '__AUTH', '_oai'];
    for (const g of globals) {
      if (window[g]) {
        try {
          const token = window[g].token || window[g].accessToken || window[g].jwt;
          if (token) {
            console.log(`[Nancy] ChatGPT token from window.${g}`);
            sendToken(token, 'global');
            return true;
          }
        } catch (e) {}
      }
    }
    return false;
  }
  
  // ── Send token to background script ──────────────────────────────────────
  
  function sendToken(token, method) {
    // Build cookie string from relevant cookies
    const cookies = document.cookie;
    const relevantCookies = cookies.split(';')
      .map(c => c.trim())
      .filter(c => 
        c.startsWith('__Secure-next-auth') ||
        c.startsWith('__Host-next-auth') ||
        c.startsWith('oai-') ||
        c.startsWith('cf_')
      )
      .join('; ');
    
    chrome.runtime.sendMessage({
      type: 'TOKEN_EXTRACTED',
      data: {
        provider: 'chatgpt',
        token: token,
        tokenType: 'session_token',
        cookie: relevantCookies,
        method: method,
        extractedAt: Date.now(),
      }
    }, (response) => {
      if (chrome.runtime.lastError) {
        console.error('[Nancy] Send error:', chrome.runtime.lastError);
      } else {
        console.log('[Nancy] Token sent successfully:', response);
      }
    });
  }
  
  // ── Main extraction ──────────────────────────────────────────────────────
  
  function extractToken() {
    console.log('[Nancy] Attempting ChatGPT token extraction...');
    
    const methods = [
      extractFromNextData,
      extractFromGlobals,
      extractFromCookies,
    ];
    
    for (const method of methods) {
      if (method()) {
        return true;
      }
    }
    
    console.log('[Nancy] No ChatGPT token found yet. Will retry on fetch intercept.');
    return false;
  }
  
  // Extract immediately and periodically
  extractToken();
  setInterval(extractToken, 60000); // Every minute
  
  // Listen for background script extraction requests
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (message.type === 'EXTRACT_TOKEN') {
      const found = extractToken();
      sendResponse({ found, provider: 'chatgpt' });
    }
    return true;
  });
  
})();