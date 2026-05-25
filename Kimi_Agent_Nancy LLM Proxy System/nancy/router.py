"""
Nancy - Request Router
Dispatches requests to appropriate provider, handles fallbacks.
FLR7, FLR19, FLR20 implementation
"""

import json
import logging
from typing import AsyncGenerator, Optional, List

from config import NancyConfig, PROVIDER_REGISTRY
from pool import ProviderPool
from providers.base import ProviderError, AuthError, RateLimitError
from providers.session_proxies import get_provider

logger = logging.getLogger("nancy.router")

class NancyRouter:
    """Main request router. All LLM calls go through here."""
    
    def __init__(self, config: NancyConfig, pool: ProviderPool):
        self.config = config
        self.pool = pool
        self.active_providers = {}  # name -> adapter instance
    
    async def chat_completions(self, request_body: dict) -> AsyncGenerator[str, None]:
        """
        Handle /v1/chat/completions request.
        OpenAI-compatible format in, OpenAI-compatible format out.
        """
        messages = request_body.get("messages", [])
        requested_model = request_body.get("model")
        stream = request_body.get("stream", False)
        
        # Try primary provider, then fallbacks
        providers_to_try = self._get_provider_chain(requested_model)
        
        last_error = None
        for provider_name in providers_to_try:
            slot = await self.pool.get_slot(provider_name)
            if not slot:
                continue
            
            try:
                adapter = self._get_adapter(provider_name)
                
                async for chunk in adapter.chat_complete(
                    messages=messages,
                    model=requested_model or "gpt-4o",
                    stream=stream,
                    token=slot.token,
                    cookie=slot.cookie,
                    temperature=request_body.get("temperature", 0.7),
                    max_tokens=request_body.get("max_tokens"),
                    chat_id=request_body.get("chat_id"),
                ):
                    yield chunk
                
                # Success - report and return
                await self.pool.report_result(slot.id, success=True)
                return
                
            except AuthError as e:
                logger.error(f"Auth error on {provider_name}: {e}")
                await self.pool.report_result(slot.id, success=False, error_code=401)
                last_error = e
                
            except RateLimitError as e:
                logger.warning(f"Rate limited on {provider_name}: {e}")
                await self.pool.report_result(slot.id, success=False, error_code=429)
                last_error = e
                
            except ProviderError as e:
                logger.error(f"Provider error on {provider_name}: {e}")
                await self.pool.report_result(slot.id, success=False, error_code=e.status_code)
                last_error = e
                
            except Exception as e:
                logger.exception(f"Unexpected error on {provider_name}: {e}")
                last_error = e
        
        # All providers exhausted
        if last_error:
            yield self._error_response(
                f"POOL_EXHAUSTED: {last_error.message}",
                status_code=getattr(last_error, 'status_code', 500)
            )
        else:
            yield self._error_response(
                self.config.pool_exhausted_message,
                status_code=self.config.pool_exhausted_code
            )
    
    def _get_provider_chain(self, requested_model: Optional[str]) -> List[str]:
        """Build fallback chain for a model request."""
        from config import MODEL_PROVIDER_MAP
        
        if requested_model:
            providers = MODEL_PROVIDER_MAP.get(requested_model, [])
            if providers:
                return providers
        
        # Default: try all session proxies first (free tier)
        session_proxies = [
            name for name, cfg in PROVIDER_REGISTRY.items()
            if cfg.provider_type.value == "session_proxy"
        ]
        return session_proxies
    
    def _get_adapter(self, provider_name: str):
        """Get or create provider adapter."""
        if provider_name not in self.active_providers:
            config = PROVIDER_REGISTRY[provider_name]
            self.active_providers[provider_name] = get_provider(provider_name, config)
        return self.active_providers[provider_name]
    
    def _error_response(self, message: str, status_code: int = 429) -> str:
        """Format error as OpenAI-compatible response."""
        return json.dumps({
            "error": {
                "message": message,
                "type": "pool_exhausted",
                "code": status_code,
            }
        })
    
    async def close(self):
        """Close all provider adapters."""
        for adapter in self.active_providers.values():
            await adapter.close()
