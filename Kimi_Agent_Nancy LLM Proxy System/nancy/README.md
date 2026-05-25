# Nancy - Web LLM Proxy

**Nancy** is a quantum-compute-style AI system that converts web session tokens from ChatGPT, DeepSeek, Kimi, Qwen, Z.ai, and NVIDIA NIM into OpenAI-compatible API endpoints. It fuels autonomous agents like Ultron with unlimited LLM capacity.

## Architecture

```
Browser (ChatGPT/Kimi/DeepSeek) 
    -> Chrome Extension (auto-extract tokens)
        -> Nancy (HF Space / Local)
            -> Weighted provider selection
                -> Session token injection
                    -> LLM Provider
                        <- Streaming response
            <- OpenAI-compatible format
```

### Three Layers

| Layer | Component | Cost |
|-------|-----------|------|
| **Layer A** | Session Proxy Fleet (ChatGPT, DeepSeek, Kimi, Qwen, Z.ai, NVIDIA NIM) | $0 (your accounts) |
| **Layer B** | Free API Pool (Groq, Gemini, Together, etc.) | $0 (free tiers) |
| **Layer C** | PROMETHEUS Engine (multi-agent reasoning) | $0 (uses Layer A+B) |

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/ghostdriveg1/Nancy.git
cd Nancy
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your session tokens
```

### 3. Run Locally

```bash
python main.py
# Server starts on http://localhost:7860
```

### 4. Install Chrome Extension

1. Open Chrome -> `chrome://extensions`
2. Enable "Developer mode"
3. Click "Load unpacked"
4. Select the `extension/` folder
5. Tokens auto-extract when you visit ChatGPT, DeepSeek, etc.

### 5. Deploy to HF Space

```bash
# Create a new HF Space (Docker template)
# Push all files except extension/
git push hf main
```

## API Usage

### Chat Completions (OpenAI-compatible)

```bash
curl -X POST http://localhost:7860/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o",
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'
```

### PROMETHEUS Reasoning

```bash
curl -X POST http://localhost:7860/v1/prometheus \
  -H "Content-Type: application/json" \
  -d '{
    "task": "Design a distributed load balancer",
    "enable_debate": true
  }'
```

### Upload Session Token

```bash
curl -X POST http://localhost:7860/admin/sessions \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "chatgpt",
    "token": "eyJhbGci...",
    "token_type": "session_token"
  }'
```

## Admin Dashboard

```bash
cd dashboard
npm install
npm run dev
# Opens at http://localhost:3000
```

Features:
- Real-time pool status
- Provider health monitoring
- Token usage charts
- Interactive test chat
- API endpoint docs

## Token Extraction (Manual)

If Chrome extension doesn't work:

### ChatGPT
1. Open DevTools (F12) -> Network tab
2. Send any message
3. Look for `POST /backend-api/lat/r`
4. Copy `Authorization: Bearer eyJ...` header value

### DeepSeek
1. Open DevTools -> Network tab
2. Send any message
3. Look for `POST /api/v0/chat/completion`
4. Copy `Authorization: Bearer ...` header

### Kimi
1. Open DevTools -> Application -> Cookies
2. Find `kimi-auth` cookie (contains JWT)
3. Copy the value

## Project Structure

```
nancy/
├── config.py              # Provider configs, model mappings
├── pool.py                # Token pool, weighted selection
├── router.py              # Request dispatch, fallbacks
├── main.py                # FastAPI app
├── providers/
│   ├── base.py            # Provider adapter base
│   └── session_proxies.py # ChatGPT, DeepSeek, Kimi, etc.
├── prometheus/
│   ├── decomposer.py      # Task hypergraph
│   ├── agents.py          # Builder, Saboteur, Alien, Sentinel
│   ├── aggregator.py      # Debate rounds, convergence
│   └── engine.py          # Main orchestrator
├── extension/             # Chrome MV3 extension
│   ├── manifest.json
│   ├── background.js
│   └── content/           # Per-domain extractors
├── dashboard/             # React admin UI
└── cf-worker.js           # Cloudflare Worker entry
```

## Cloudflare Tunnel Setup

For IP routing (avoids 401s):

```bash
# Install cloudflared
# Authenticate
cloudflared tunnel login

# Create tunnel
cloudflared tunnel create nancy

# Route
cloudflared tunnel route dns nancy nancy.yourdomain.com

# Run
cloudflared tunnel run nancy
```

## PROMETHEUS Engine

Multi-agent reasoning system:
- **Builder**: Designs solutions
- **Saboteur**: Attacks solutions
- **Alien**: Proposes unconventional ideas
- **Sentinel**: Verifies final output

## Environment Variables

| Variable | Description |
|----------|-------------|
| `CHATGPT_TOKEN_0` | ChatGPT JWT session token |
| `DEEPSEEK_TOKEN_0` | DeepSeek Bearer token |
| `KIMI_TOKEN_0` | Kimi JWT token |
| `QWEN_TOKEN_0` | Qwen JWT token |
| `ZAI_TOKEN_0` | Z.ai JWT token |
| `NVIDIA_TOKEN_0` | NVIDIA API key |
| `PORT` | Server port (default: 7860) |
| `PROMETHEUS_ENABLED` | Enable reasoning engine |

## License

MIT - Educational use. Respect provider Terms of Service.

---

**Built by Ghost (ChemE, SVNIT Surat) to fuel Ultron**