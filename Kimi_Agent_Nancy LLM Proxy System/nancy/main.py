"""
Nancy - FastAPI Main Application
/v1/chat/completions, /v1/prometheus, /admin/sessions, /health
FLR19 (CORS), FLR23 (async background tasks)
"""

import os
import json
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel, Field
import uvicorn

from config import NancyConfig, PROVIDER_REGISTRY, ProviderType
from pool import ProviderPool
from router import NancyRouter
from prometheus.engine import PrometheusEngine

# ── Logging Setup ───────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(name)-25s | %(levelname)-8s | %(message)s',
)
logger = logging.getLogger("nancy.main")

# ── Pydantic Models ─────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatCompletionRequest(BaseModel):
    model: Optional[str] = "gpt-4o"
    messages: List[ChatMessage]
    stream: bool = False
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    chat_id: Optional[str] = None  # Provider-specific

class SessionUploadRequest(BaseModel):
    provider: str
    token: str
    token_type: str = "session_token"
    cookie: Optional[str] = None

class SessionResponse(BaseModel):
    slot_id: str
    provider: str
    status: str

class HealthResponse(BaseModel):
    status: str
    version: str
    uptime: float
    pool_status: Dict[str, Any]

class PrometheusRequest(BaseModel):
    task: str
    enable_debate: bool = True
    max_rounds: Optional[int] = 3

# ── Global State ────────────────────────────────────────────────────────────

config: NancyConfig = None
pool: ProviderPool = None
router: NancyRouter = None
prometheus_engine: PrometheusEngine = None
start_time: float = 0

# ── Lifespan ────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: init on start, cleanup on stop."""
    global config, pool, router, prometheus_engine, start_time
    import time
    
    start_time = time.time()
    config = NancyConfig.from_env()
    
    logger.info(f"🚀 Nancy {config.app_name} v{config.version} starting...")
    
    # Initialize pool
    pool = ProviderPool(config)
    await pool.initialize()
    
    # Initialize router
    router = NancyRouter(config, pool)
    
    # Initialize PROMETHEUS
    prometheus_engine = PrometheusEngine(config.prometheus)
    
    # Start background session refresh task
    asyncio.create_task(pool.refresh_sessions())
    
    logger.info("✅ Nancy ready")
    yield
    
    # Cleanup
    logger.info("🛑 Nancy shutting down...")
    await router.close()

# ── FastAPI App ─────────────────────────────────────────────────────────────

app = FastAPI(
    title="Nancy - Web LLM Proxy",
    description="Convert web session tokens into OpenAI-compatible API endpoints",
    version="1.0.0",
    lifespan=lifespan,
)

# FLR19: CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins if config else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

# ── Middleware ──────────────────────────────────────────────────────────────

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add request ID tracking."""
    import uuid
    request_id = str(uuid.uuid4())[:12]
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

# ── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with basic info."""
    return {
        "name": "Nancy",
        "version": "1.0.0",
        "description": "Web LLM Proxy - Session Token Harvester & API Router",
        "endpoints": {
            "chat": "/v1/chat/completions",
            "prometheus": "/v1/prometheus",
            "sessions": "/admin/sessions",
            "health": "/health",
        },
        "providers": list(PROVIDER_REGISTRY.keys()),
    }

@app.post("/v1/chat/completions", tags=["Chat"])
async def chat_completions(request: ChatCompletionRequest):
    """
    OpenAI-compatible chat completions endpoint.
    Routes to best available provider based on model and pool state.
    """
    if not router:
        raise HTTPException(status_code=503, detail="Router not initialized")
    
    body = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "stream": request.stream,
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
        "chat_id": request.chat_id,
    }
    
    if request.stream:
        return StreamingResponse(
            router.chat_completions(body),
            media_type="text/event-stream",
        )
    else:
        # Collect all chunks for non-streaming
        chunks = []
        async for chunk in router.chat_completions(body):
            chunks.append(chunk)
        
        # Return last valid JSON chunk
        for chunk in reversed(chunks):
            try:
                data = json.loads(chunk)
                if "error" not in data:
                    return JSONResponse(content=data)
            except json.JSONDecodeError:
                pass
        
        # Error response
        error_msg = "Unknown error"
        for chunk in chunks:
            try:
                data = json.loads(chunk)
                if "error" in data:
                    error_msg = data["error"]["message"]
                    break
            except:
                pass
        
        raise HTTPException(status_code=429, detail=error_msg)

@app.post("/v1/prometheus", tags=["PROMETHEUS"])
async def prometheus_solve(request: PrometheusRequest):
    """
    PROMETHEUS reasoning engine endpoint.
    Multi-agent debate for complex tasks.
    FLR23: Returns immediately with task ID, polls for result.
    """
    if not prometheus_engine:
        raise HTTPException(status_code=503, detail="PROMETHEUS not initialized")
    
    # Simple LLM call wrapper
    async def llm_call(prompt: str) -> str:
        # Use the router to make LLM calls
        messages = [{"role": "user", "content": prompt}]
        body = {
            "model": "gpt-4o",
            "messages": messages,
            "stream": False,
            "temperature": 0.7,
        }
        chunks = []
        async for chunk in router.chat_completions(body):
            chunks.append(chunk)
        
        for chunk in reversed(chunks):
            try:
                data = json.loads(chunk)
                if "choices" in data:
                    return data["choices"][0]["message"]["content"]
            except:
                pass
        return "Error: Could not get LLM response"
    
    # Run PROMETHEUS
    try:
        result = await prometheus_engine.solve(request.task, llm_call)
        return result
    except Exception as e:
        logger.exception("PROMETHEUS failed")
        raise HTTPException(status_code=500, detail=f"PROMETHEUS error: {str(e)}")

@app.post("/admin/sessions", response_model=SessionResponse, tags=["Admin"])
async def add_session(request: SessionUploadRequest):
    """
    Add a new session token to the pool.
    Called by Chrome extension to upload harvested tokens.
    """
    if not pool:
        raise HTTPException(status_code=503, detail="Pool not initialized")
    
    if request.provider not in PROVIDER_REGISTRY:
        raise HTTPException(
            status_code=400, 
            detail=f"Unknown provider: {request.provider}. Available: {list(PROVIDER_REGISTRY.keys())}"
        )
    
    slot_id = await pool.add_session(
        provider=request.provider,
        token=request.token,
        token_type=request.token_type,
        cookie=request.cookie,
    )
    
    logger.info(f"Session added: {slot_id} for {request.provider}")
    
    return SessionResponse(
        slot_id=slot_id,
        provider=request.provider,
        status="active",
    )

@app.get("/admin/sessions", tags=["Admin"])
async def list_sessions():
    """List all active sessions in the pool."""
    if not pool:
        raise HTTPException(status_code=503, detail="Pool not initialized")
    
    return pool.get_pool_status()

@app.delete("/admin/sessions/{slot_id}", tags=["Admin"])
async def remove_session(slot_id: str):
    """Remove a session from the pool."""
    if not pool:
        raise HTTPException(status_code=503, detail="Pool not initialized")
    
    success = await pool.remove_session(slot_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Session {slot_id} not found")
    
    return {"status": "removed", "slot_id": slot_id}

@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health():
    """Health check endpoint. Returns pool status and system info."""
    import time
    
    pool_status = pool.get_pool_status() if pool else {}
    total_tokens = sum(s["total"] for s in pool_status.values())
    active_tokens = sum(s["active"] for s in pool_status.values())
    
    return HealthResponse(
        status="healthy" if active_tokens > 0 else "degraded",
        version="1.0.0",
        uptime=time.time() - start_time,
        pool_status={
            "providers": pool_status,
            "summary": {
                "total_providers": len(PROVIDER_REGISTRY),
                "total_tokens": total_tokens,
                "active_tokens": active_tokens,
            },
        },
    )

@app.get("/health/providers", tags=["Health"])
async def provider_list():
    """List all configured providers and their models."""
    return {
        name: {
            "type": cfg.provider_type.value,
            "models": cfg.models,
            "rpm_limit": cfg.rpm_limit,
            "concurrency": cfg.concurrency,
        }
        for name, cfg in PROVIDER_REGISTRY.items()
    }

# ── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    port = int(os.getenv("PORT", "7860"))
    host = os.getenv("HOST", "0.0.0.0")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=os.getenv("NANCY_DEBUG", "false").lower() == "true",
        log_level="info",
    )
