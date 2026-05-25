"""
Nancy - Web LLM Proxy Configuration
Layer B: Legit Free API Pool + Layer A: Session Proxy Fleet
FLR7-FLR13 implementation
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from enum import Enum

# ── Provider Type Enum ──────────────────────────────────────────────────────

class ProviderType(str, Enum):
    SESSION_PROXY = "session_proxy"   # Web session tokens (ChatGPT, DeepSeek, etc.)
    LEGIT_API = "legit_api"           # Free tier APIs (Groq, Gemini, etc.)

# ── Provider Configuration ──────────────────────────────────────────────────

@dataclass
class ProviderConfig:
    name: str
    provider_type: ProviderType
    base_url: str
    auth_header: str = "Authorization"
    auth_prefix: str = "Bearer"
    timeout: int = 30
    concurrency: int = 5
    models: List[str] = field(default_factory=list)
    env_key_pattern: str = ""  # e.g., CHATGPT_TOKEN_0..N
    
    # Session-specific
    cookie_required: bool = False
    cookie_name: Optional[str] = None
    
    # Rate limiting
    rpm_limit: int = 20  # requests per minute
    daily_limit: int = 1000

# ── Provider Registry ───────────────────────────────────────────────────────

PROVIDER_REGISTRY: Dict[str, ProviderConfig] = {
    # ── Session Proxy Fleet (Layer A) ─────────────────────────────────────
    "chatgpt": ProviderConfig(
        name="chatgpt",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://chatgpt.com/backend-api",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=3,
        models=["gpt-4o", "gpt-4o-mini", "o3-mini", "o1"],
        env_key_pattern="CHATGPT_TOKEN",
        cookie_required=True,
        cookie_name="__Secure-next-auth.session-token",
        rpm_limit=10,
        daily_limit=500,
    ),
    "deepseek": ProviderConfig(
        name="deepseek",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://chat.deepseek.com/api/v0",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=3,
        models=["deepseek-chat", "deepseek-reasoner"],
        env_key_pattern="DEEPSEEK_TOKEN",
        cookie_required=True,
        cookie_name="ds_session_id",
        rpm_limit=15,
        daily_limit=800,
    ),
    "kimi": ProviderConfig(
        name="kimi",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://www.kimi.com/apiv2",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=3,
        models=["kimi-k2.5", "kimi-k2.6"],
        env_key_pattern="KIMI_TOKEN",
        cookie_required=True,
        cookie_name="kimi-auth",
        rpm_limit=15,
        daily_limit=600,
    ),
    "qwen": ProviderConfig(
        name="qwen",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://chat.qwen.ai/api/v2",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=3,
        models=["qwen-max", "qwen-plus", "qwen-turbo"],
        env_key_pattern="QWEN_TOKEN",
        cookie_required=True,
        cookie_name="token",
        rpm_limit=15,
        daily_limit=800,
    ),
    "zai": ProviderConfig(
        name="zai",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://chat.z.ai/api/v1",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=3,
        models=["glm-4", "glm-4-plus"],
        env_key_pattern="ZAI_TOKEN",
        cookie_required=True,
        cookie_name="token",
        rpm_limit=15,
        daily_limit=600,
    ),
    "nvidia_nim": ProviderConfig(
        name="nvidia_nim",
        provider_type=ProviderType.SESSION_PROXY,
        base_url="https://integrate.api.nvidia.com/v1",
        auth_header="Authorization",
        auth_prefix="Bearer",
        timeout=60,
        concurrency=2,
        models=["nvidia/llama-3.1-nemotron-70b", "nvidia/nemotron-4-340b"],
        env_key_pattern="NVIDIA_TOKEN",
        cookie_required=False,
        rpm_limit=10,
        daily_limit=400,
    ),
    # ── Legit Free API Pool (Layer B) ─────────────────────────────────────
    "groq": ProviderConfig(
        name="groq",
        provider_type=ProviderType.LEGIT_API,
        base_url="https://api.groq.com/openai/v1",
        timeout=30,
        concurrency=10,
        models=["llama-3.3-70b", "mixtral-8x7b", "gemma2-9b"],
        env_key_pattern="GROQ_KEY",
        rpm_limit=30,
        daily_limit=14400,
    ),
    "gemini": ProviderConfig(
        name="gemini",
        provider_type=ProviderType.LEGIT_API,
        base_url="https://generativelanguage.googleapis.com/v1beta",
        timeout=60,
        concurrency=5,
        models=["gemini-2.5-pro", "gemini-2.5-flash"],
        env_key_pattern="GEMINI_KEY",
        rpm_limit=15,
        daily_limit=1500,
    ),
    "together": ProviderConfig(
        name="together",
        provider_type=ProviderType.LEGIT_API,
        base_url="https://api.together.xyz/v1",
        timeout=30,
        concurrency=5,
        models=["llama-3.3-70b", "deepseek-v3"],
        env_key_pattern="TOGETHER_KEY",
        rpm_limit=30,
        daily_limit=1000,
    ),
    "openrouter": ProviderConfig(
        name="openrouter",
        provider_type=ProviderType.LEGIT_API,
        base_url="https://openrouter.ai/api/v1",
        timeout=30,
        concurrency=5,
        models=["openrouter/auto"],
        env_key_pattern="OPENROUTER_KEY",
        rpm_limit=20,
        daily_limit=500,
    ),
}

# ── Model-to-Provider Mapping ──────────────────────────────────────────────

MODEL_PROVIDER_MAP: Dict[str, List[str]] = {
    "gpt-4o": ["chatgpt"],
    "gpt-4o-mini": ["chatgpt"],
    "o3-mini": ["chatgpt"],
    "o1": ["chatgpt"],
    "deepseek-chat": ["deepseek"],
    "deepseek-reasoner": ["deepseek"],
    "kimi-k2.5": ["kimi"],
    "kimi-k2.6": ["kimi"],
    "qwen-max": ["qwen"],
    "qwen-plus": ["qwen"],
    "qwen-turbo": ["qwen"],
    "glm-4": ["zai"],
    "glm-4-plus": ["zai"],
    "nvidia/llama-3.1-nemotron-70b": ["nvidia_nim"],
    "nvidia/nemotron-4-340b": ["nvidia_nim"],
    "llama-3.3-70b": ["groq", "together"],
    "mixtral-8x7b": ["groq"],
    "gemma2-9b": ["groq"],
    "gemini-2.5-pro": ["gemini"],
    "gemini-2.5-flash": ["gemini"],
    "deepseek-v3": ["together"],
    "openrouter/auto": ["openrouter"],
}

# ── PROMETHEUS Configuration ────────────────────────────────────────────────

@dataclass
class PrometheusConfig:
    enabled: bool = True
    debate_rounds: int = 3
    parallel_branches: int = 5
    convergence_threshold: float = 0.85
    alien_branch_probability: float = 0.3
    max_tokens_per_agent: int = 4000
    timeout_per_round: int = 120
    
    # Agent roles
    agent_roles: List[str] = field(default_factory=lambda: [
        "builder",      # Designs solution
        "saboteur",     # Attacks solution blind
        "alien",        # Proposes unthinkable
        "sentinel",     # Gemini 2.5 Pro verification
    ])

# ── Global Config Singleton ─────────────────────────────────────────────────

@dataclass
class NancyConfig:
    app_name: str = "Nancy"
    version: str = "1.0.0"
    debug: bool = False
    
    # Server
    host: str = "0.0.0.0"
    port: int = 7860  # HF Space default
    
    # Pool
    pool_exhausted_code: int = 429
    pool_exhausted_message: str = "POOL_EXHAUSTED: All providers unavailable"
    
    # Session management
    session_ttl: int = 7200  # 2 hours
    session_refresh_buffer: int = 300  # 5 min before expiry
    
    # Rate limiting
    leaky_bucket_rate: float = 0.33  # 20 req/min = 1/3 sec
    leaky_bucket_capacity: int = 5
    
    # CORS
    cors_origins: List[str] = field(default_factory=lambda: [
        "http://localhost",
        "http://localhost:8000",
        "http://localhost:3000",
        "https://*.huggingface.space",
        "https://*.hf.space",
        "chrome-extension://*",
    ])
    
    # Prometheus
    prometheus: PrometheusConfig = field(default_factory=PrometheusConfig)
    
    @classmethod
    def from_env(cls) -> "NancyConfig":
        """Load config from environment variables."""
        config = cls()
        config.debug = os.getenv("NANCY_DEBUG", "false").lower() == "true"
        config.port = int(os.getenv("PORT", "7860"))
        config.session_ttl = int(os.getenv("SESSION_TTL", "7200"))
        
        # Load CORS origins from env
        cors = os.getenv("CORS_ORIGINS", "")
        if cors:
            config.cors_origins = [o.strip() for o in cors.split(",")]
        
        return config

# ── Utility: Load indexed env vars (KEY_0, KEY_1, ...) ──────────────────────

def load_indexed_env_vars(prefix: str) -> List[str]:
    """Load indexed environment variables like GROQ_KEY_0, GROQ_KEY_1, etc."""
    keys = []
    i = 0
    while True:
        key = os.getenv(f"{prefix}_{i}")
        if not key:
            # Also try without index (single key)
            if i == 0:
                key = os.getenv(prefix)
                if key:
                    keys.append(key)
            break
        keys.append(key)
        i += 1
    return keys

def get_provider_tokens(provider_name: str) -> List[Dict[str, str]]:
    """Get all tokens/keys for a provider from environment."""
    provider = PROVIDER_REGISTRY.get(provider_name)
    if not provider:
        return []
    
    tokens = []
    if provider.provider_type == ProviderType.LEGIT_API:
        # API keys
        keys = load_indexed_env_vars(provider.env_key_pattern)
        for k in keys:
            tokens.append({"type": "api_key", "value": k})
    else:
        # Session tokens + cookies
        session_tokens = load_indexed_env_vars(provider.env_key_pattern)
        for st in session_tokens:
            entry = {"type": "session_token", "value": st}
            # Check for associated cookie
            cookie = os.getenv(f"{provider.env_key_pattern}_COOKIE")
            if cookie:
                entry["cookie"] = cookie
            tokens.append(entry)
    
    return tokens

# ── OpenAI-compatible response formatters ───────────────────────────────────

def format_openai_response(content: str, model: str, finish_reason: str = "stop") -> dict:
    """Format response as OpenAI chat completion."""
    import time
    import uuid
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "message": {
                "role": "assistant",
                "content": content,
            },
            "finish_reason": finish_reason,
        }],
        "usage": {
            "prompt_tokens": -1,
            "completion_tokens": -1,
            "total_tokens": -1,
        },
    }

def format_openai_stream_chunk(content: str, model: str, finish: bool = False) -> dict:
    """Format a streaming chunk as OpenAI SSE."""
    import time
    import uuid
    if finish:
        return {
            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
            "object": "chat.completion.chunk",
            "created": int(time.time()),
            "model": model,
            "choices": [{
                "index": 0,
                "delta": {},
                "finish_reason": "stop",
            }],
        }
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{
            "index": 0,
            "delta": {"content": content},
            "finish_reason": None,
        }],
    }