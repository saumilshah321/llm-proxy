"""
Nancy - Base Provider Adapter
All provider adapters inherit from this.
"""

import json
import logging
from abc import ABC, abstractmethod
from typing import AsyncGenerator, Dict, Any, Optional
import httpx

logger = logging.getLogger("nancy.providers")

class ProviderError(Exception):
    """Base provider error."""
    def __init__(self, message: str, status_code: int = 500, provider: str = "unknown"):
        self.message = message
        self.status_code = status_code
        self.provider = provider
        super().__init__(f"[{provider}] {message}")

class AuthError(ProviderError):
    """Authentication failed (401/403)."""
    def __init__(self, provider: str = "unknown"):
        super().__init__("Authentication failed", 401, provider)

class RateLimitError(ProviderError):
    """Rate limited (429)."""
    def __init__(self, provider: str = "unknown", retry_after: int = 60):
        self.retry_after = retry_after
        super().__init__(f"Rate limited, retry after {retry_after}s", 429, provider)

class BaseProvider(ABC):
    """Abstract base for all LLM providers."""
    
    def __init__(self, config: Any):
        self.config = config
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(config.timeout),
            limits=httpx.Limits(max_connections=config.concurrency * 2),
            http2=True,
        )
    
    @abstractmethod
    async def chat_complete(self, messages: list, model: str, 
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        """Send chat completion request. Yields content chunks."""
        pass
    
    @abstractmethod
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        """Build request headers with auth."""
        pass
    
    async def close(self):
        await self.client.aclose()
