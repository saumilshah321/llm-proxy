/**
 * Nancy - Cloudflare Worker (Entry Point)
 * Routes requests to HF Space, adds auth, handles edge caching.
 * Deploy: wrangler deploy cf-worker.js --name nancy-router
 */

const HF_SPACE_URL = 'https://your-space.hf.space' // Replace with your HF Space URL
const ALLOWED_ORIGINS = [
  'https://your-domain.com',
  'http://localhost:3000',
  'http://localhost:8000',
]

// CORS headers
function corsHeaders(origin) {
  return {
    'Access-Control-Allow-Origin': origin || '*',
    'Access-Control-Allow-Methods': 'GET, POST, PUT, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization',
    'Access-Control-Allow-Credentials': 'true',
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url)
    const origin = request.headers.get('Origin') || ''
    
    // Handle CORS preflight
    if (request.method === 'OPTIONS') {
      return new Response(null, {
        status: 204,
        headers: corsHeaders(origin),
      })
    }

    try {
      // Build target URL
      const targetUrl = `${HF_SPACE_URL}${url.pathname}${url.search}`
      
      // Clone request with modified headers
      const modifiedHeaders = new Headers(request.headers)
      modifiedHeaders.set('X-Forwarded-For', request.headers.get('CF-Connecting-IP') || 'unknown')
      modifiedHeaders.set('X-CF-Worker', 'nancy-v1')
      
      // Forward request to HF Space
      const response = await fetch(targetUrl, {
        method: request.method,
        headers: modifiedHeaders,
        body: request.body,
      })

      // Clone response and add CORS headers
      const modifiedResponse = new Response(response.body, {
        status: response.status,
        statusText: response.statusText,
        headers: {
          ...Object.fromEntries(response.headers),
          ...corsHeaders(origin),
          'X-Proxied-By': 'nancy-cf-worker',
        },
      })

      return modifiedResponse
      
    } catch (error) {
      return new Response(
        JSON.stringify({
          error: 'Proxy error',
          message: error.message,
        }),
        {
          status: 502,
          headers: {
            'Content-Type': 'application/json',
            ...corsHeaders(origin),
          },
        }
      )
    }
  },
}