"""
Nancy - Session Proxy Adapters
Handles ChatGPT, DeepSeek, Kimi, Qwen, Z.ai, NVIDIA NIM via session tokens.
FLR14, FLR15, FLR16, FLR17, FLR18, FLR20 implementation
"""

import json
import logging
from typing import AsyncGenerator, Dict, Optional
import httpx

from providers.base import BaseProvider, ProviderError, AuthError, RateLimitError
from config import format_openai_stream_chunk, format_openai_response

logger = logging.getLogger("nancy.session_proxies")

# ── ChatGPT Session Proxy ───────────────────────────────────────────────────

class ChatGPTProvider(BaseProvider):
    """ChatGPT via web session token."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        cookie = kwargs.get("cookie")
        
        # ChatGPT uses a different endpoint structure
        headers = self.get_headers(token, cookie)
        
        # Convert messages to ChatGPT format
        payload = {
            "action": "next",
            "messages": [
                {
                    "id": f"msg_{i}",
                    "author": {"role": m["role"]},
                    "content": {"content_type": "text", "parts": [m["content"]]},
                    "metadata": {}
                }
                for i, m in enumerate(messages)
            ],
            "model": "gpt-4o",  # Map model
            "timezone_offset_min": -330,
            "suggestions": [],
            "history_and_training_disabled": False,
            "conversation_mode": {"kind": "primary_assistant"},
            "force_paragen": False,
            "force_rate_limit": False,
        }
        
        try:
            response = await self.client.post(
                f"{self.config.base_url}/conversation",
                headers=headers,
                json=payload,
                follow_redirects=True
            )
            
            if response.status_code == 401:
                raise AuthError("chatgpt")
            elif response.status_code == 429:
                raise RateLimitError("chatgpt")
            elif response.status_code != 200:
                raise ProviderError(f"HTTP {response.status_code}: {response.text[:200]}", 
                                    response.status_code, "chatgpt")
            
            # ChatGPT returns SSE-like streaming data
            text = response.text
            # Extract message content from the response
            lines = text.strip().split('\n')
            full_content = ""
            for line in lines:
                if line.startswith('data: '):
                    data = line[6:]
                    if data == '[DONE]':
                        break
                    try:
                        obj = json.loads(data)
                        if 'message' in obj and 'content' in obj['message']:
                            parts = obj['message']['content'].get('parts', [''])
                            if parts:
                                full_content = parts[0]
                    except (json.JSONDecodeError, KeyError):
                        pass
            
            if stream:
                # Simulate streaming
                chunk_size = 4
                for i in range(0, len(full_content), chunk_size):
                    chunk = full_content[i:i+chunk_size]
                    yield f"data: {json.dumps(format_openai_stream_chunk(chunk, model))}\n\n"
                yield f"data: {json.dumps(format_openai_stream_chunk('', model, finish=True))}\n\n"
                yield "data: [DONE]\n\n"
            else:
                yield json.dumps(format_openai_response(full_content or "(empty)", model))
                
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "chatgpt")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "https://chatgpt.com",
            "Referer": "https://chatgpt.com/",
        }
        if cookie:
            headers["Cookie"] = cookie
        return headers

# ── DeepSeek Session Proxy ──────────────────────────────────────────────────

class DeepSeekProvider(BaseProvider):
    """DeepSeek via web session token."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        cookie = kwargs.get("cookie")
        
        headers = self.get_headers(token, cookie)
        
        # Map model names
        ds_model = "deepseek-chat" if "chat" in model else "deepseek-reasoner"
        
        payload = {
            "chat_session_id": kwargs.get("chat_session_id", ""),
            "parent_message_id": kwargs.get("parent_message_id", ""),
            "prompt": messages[-1]["content"] if messages else "",
            "ref_file_ids": [],
            "thinking_enabled": "reasoner" in model,
            "model": ds_model,
        }
        
        try:
            async with self.client.stream(
                "POST",
                f"{self.config.base_url}/chat/completion",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code == 401:
                    raise AuthError("deepseek")
                elif response.status_code == 429:
                    raise RateLimitError("deepseek")
                
                if stream:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data == "[DONE]":
                                yield "data: [DONE]\n\n"
                                break
                            try:
                                parsed = json.loads(data)
                                content = parsed.get("choices", [{}])[0].get("delta", {}).get("content", "")
                                if content:
                                    yield f"data: {json.dumps(format_openai_stream_chunk(content, model))}\n\n"
                            except (json.JSONDecodeError, KeyError):
                                pass
                    yield f"data: {json.dumps(format_openai_stream_chunk('', model, finish=True))}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    full_text = ""
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                parsed = json.loads(line[6:])
                                content = parsed.get("choices", [{}])[0].get("delta", {}).get("content", "")
                                full_text += content
                            except:
                                pass
                    yield json.dumps(format_openai_response(full_text or "(empty)", model))
                    
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "deepseek")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://chat.deepseek.com",
            "Referer": "https://chat.deepseek.com/",
            "X-App-Version": "2.0.0",
            "X-Client-Locale": "en_US",
            "X-Client-Platform": "web",
            "X-Client-Version": "2.0.0",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        if cookie:
            headers["Cookie"] = f"ds_session_id={cookie}"
        return headers

# ── Kimi Session Proxy ──────────────────────────────────────────────────────

class KimiProvider(BaseProvider):
    """Kimi via web session token (JWT from kimi-auth cookie)."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        cookie = kwargs.get("cookie")
        
        headers = self.get_headers(token, cookie)
        
        # Kimi uses Connect protocol
        payload = {
            "model": model.replace("kimi-", ""),
            "messages": messages,
            "stream": stream,
            "temperature": kwargs.get("temperature", 0.7),
        }
        
        try:
            response = await self.client.post(
                f"{self.config.base_url}/chat",
                headers=headers,
                json=payload,
            )
            
            if response.status_code == 401:
                raise AuthError("kimi")
            elif response.status_code == 429:
                raise RateLimitError("kimi")
            
            result = response.json()
            content = result.get("message", {}).get("content", "") or "(empty)"
            
            if stream:
                for i in range(0, len(content), 4):
                    chunk = content[i:i+4]
                    yield f"data: {json.dumps(format_openai_stream_chunk(chunk, model))}\n\n"
                yield f"data: {json.dumps(format_openai_stream_chunk('', model, finish=True))}\n\n"
                yield "data: [DONE]\n\n"
            else:
                yield json.dumps(format_openai_response(content, model))
                
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "kimi")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/connect+json",
            "Accept": "*/*",
            "Connect-Protocol-Version": "1",
            "Origin": "https://www.kimi.com",
            "Referer": "https://www.kimi.com/en",
            "X-Language": "en-US",
            "X-Msh-Device-Id": kwargs.get("device_id", "default"),
            "X-Msh-Platform": "web",
            "X-Msh-Version": "1.0.0",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        if cookie:
            headers["Cookie"] = f"kimi-auth={cookie}"
        return headers

# ── Qwen Session Proxy ──────────────────────────────────────────────────────

class QwenProvider(BaseProvider):
    """Qwen (Alibaba) via web session token."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        cookie = kwargs.get("cookie")
        
        headers = self.get_headers(token, cookie)
        
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
            "chat_id": kwargs.get("chat_id", ""),
        }
        
        try:
            async with self.client.stream(
                "POST",
                f"{self.config.base_url}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code == 401:
                    raise AuthError("qwen")
                elif response.status_code == 429:
                    raise RateLimitError("qwen")
                
                if stream:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data == "[DONE]":
                                yield "data: [DONE]\n\n"
                                break
                            yield f"data: {data}\n\n"
                    yield f"data: {json.dumps(format_openai_stream_chunk('', model, finish=True))}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    text = await response.aread()
                    yield text.decode()
                    
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "qwen")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://chat.qwen.ai",
            "Referer": "https://chat.qwen.ai/",
            "Version": "0.2.57",
            "Source": "web",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        if cookie:
            headers["Cookie"] = cookie
        return headers

# ── Z.ai (GLM) Session Proxy ────────────────────────────────────────────────

class ZaiProvider(BaseProvider):
    """Z.ai (ChatGLM) via web session token."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        cookie = kwargs.get("cookie")
        
        headers = self.get_headers(token, cookie)
        
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
        }
        
        try:
            async with self.client.stream(
                "POST",
                f"{self.config.base_url}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code == 401:
                    raise AuthError("zai")
                elif response.status_code == 429:
                    raise RateLimitError("zai")
                
                if stream:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            yield f"data: {line[6:]}\n\n"
                    yield f"data: {json.dumps(format_openai_stream_chunk('', model, finish=True))}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    text = await response.aread()
                    yield text.decode()
                    
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "zai")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://chat.z.ai",
            "Referer": "https://chat.z.ai/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        if cookie:
            headers["Cookie"] = cookie
        return headers

# ── NVIDIA NIM Session Proxy ────────────────────────────────────────────────

class NvidiaNimProvider(BaseProvider):
    """NVIDIA NIM via session/bearer token."""
    
    async def chat_complete(self, messages: list, model: str,
                           stream: bool = False, **kwargs) -> AsyncGenerator[str, None]:
        token = kwargs.get("token")
        
        headers = self.get_headers(token)
        
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        
        try:
            async with self.client.stream(
                "POST",
                f"{self.config.base_url}/chat/completions",
                headers=headers,
                json=payload,
            ) as response:
                if response.status_code == 401:
                    raise AuthError("nvidia_nim")
                elif response.status_code == 429:
                    raise RateLimitError("nvidia_nim")
                
                if stream:
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            yield f"data: {line[6:]}\n\n"
                    yield "data: [DONE]\n\n"
                else:
                    text = await response.aread()
                    yield text.decode()
                    
        except httpx.HTTPError as e:
            raise ProviderError(f"Request failed: {str(e)}", 502, "nvidia_nim")
    
    def get_headers(self, token: str, cookie: Optional[str] = None) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "NV-Client-Id": "nancy-proxy",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }

# ── Provider Factory ────────────────────────────────────────────────────────

PROVIDER_CLASSES = {
    "chatgpt": ChatGPTProvider,
    "deepseek": DeepSeekProvider,
    "kimi": KimiProvider,
    "qwen": QwenProvider,
    "zai": ZaiProvider,
    "nvidia_nim": NvidiaNimProvider,
}

def get_provider(name: str, config) -> BaseProvider:
    """Factory: create provider adapter by name."""
    cls = PROVIDER_CLASSES.get(name)
    if not cls:
        raise ValueError(f"Unknown provider: {name}")
    return cls(config)
