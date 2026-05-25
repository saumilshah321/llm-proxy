"""
Nancy - Token Pool Manager
Handles weighted provider selection, session lifecycle, and rate limiting.
FLR7, FLR11, FLR20 implementation
"""

import asyncio
import time
import random
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from config import (
    PROVIDER_REGISTRY, ProviderType, get_provider_tokens,
    NancyConfig, ProviderConfig
)

logger = logging.getLogger("nancy.pool")

# ── Session State ───────────────────────────────────────────────────────────

class SessionState(str, Enum):
    ACTIVE = "active"
    EXPIRING = "expiring"    # Within refresh buffer
    EXHAUSTED = "exhausted"  # Rate limit hit
    DEAD = "dead"            # 401/403 received

@dataclass
class TokenSlot:
    """A single token entry in the pool."""
    id: str
    provider: str
    token: str
    token_type: str  # "session_token" | "api_key"
    cookie: Optional[str] = None
    state: SessionState = SessionState.ACTIVE
    created_at: float = field(default_factory=time.time)
    last_used: float = field(default_factory=time.time)
    use_count: int = 0
    error_count: int = 0
    rate_limit_reset: float = 0
    weight: float = 1.0

    @property
    def is_available(self) -> bool:
        if self.state in (SessionState.DEAD, SessionState.EXHAUSTED):
            return False
        if self.state == SessionState.EXHAUSTED and time.time() < self.rate_limit_reset:
            return False
        return True

    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at

# ── Leaky Bucket Rate Limiter ───────────────────────────────────────────────

@dataclass
class LeakyBucket:
    """Token bucket for rate limiting per provider."""
    rate: float = 1.0/3.0   # tokens per second (20/min default)
    capacity: int = 5        # burst capacity
    tokens: float = field(default=5.0)
    last_update: float = field(default_factory=time.time)
    
    def acquire(self) -> bool:
        now = time.time()
        elapsed = now - self.last_update
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_update = now
        
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False

# ── Provider Pool ───────────────────────────────────────────────────────────

class ProviderPool:
    """Manages all token slots across all providers."""
    
    def __init__(self, config: NancyConfig):
        self.config = config
        self.slots: Dict[str, List[TokenSlot]] = {}  # provider -> slots
        self.buckets: Dict[str, LeakyBucket] = {}    # provider -> bucket
        self.semaphores: Dict[str, asyncio.Semaphore] = {}
        self._lock = asyncio.Lock()
        self._initialized = False
        
        # Initialize structures for all providers
        for name, pc in PROVIDER_REGISTRY.items():
            self.slots[name] = []
            self.buckets[name] = LeakyBucket(
                rate=pc.rpm_limit / 60.0,
                capacity=min(pc.concurrency, 5)
            )
            self.semaphores[name] = asyncio.Semaphore(pc.concurrency)
    
    async def initialize(self):
        """Load tokens from environment and populate pool."""
        if self._initialized:
            return
        
        async with self._lock:
            total = 0
            for provider_name in PROVIDER_REGISTRY:
                tokens = get_provider_tokens(provider_name)
                for i, t in enumerate(tokens):
                    slot_id = f"{provider_name}_{i}_{int(time.time()*1000)}"
                    slot = TokenSlot(
                        id=slot_id,
                        provider=provider_name,
                        token=t["value"],
                        token_type=t.get("type", "session_token"),
                        cookie=t.get("cookie"),
                    )
                    self.slots[provider_name].append(slot)
                    total += 1
                
                logger.info(f"Loaded {len(tokens)} tokens for {provider_name}")
            
            self._initialized = True
            logger.info(f"Pool initialized with {total} total tokens across {len(PROVIDER_REGISTRY)} providers")
    
    async def add_session(self, provider: str, token: str, 
                          token_type: str = "session_token",
                          cookie: Optional[str] = None) -> str:
        """Add a new session token (called by /admin/sessions endpoint)."""
        async with self._lock:
            slot_id = f"{provider}_{len(self.slots.get(provider, []))}_{int(time.time()*1000)}"
            slot = TokenSlot(
                id=slot_id,
                provider=provider,
                token=token,
                token_type=token_type,
                cookie=cookie,
            )
            if provider not in self.slots:
                self.slots[provider] = []
            self.slots[provider].append(slot)
            
            logger.info(f"Added session {slot_id} for {provider}")
            return slot_id
    
    async def remove_session(self, slot_id: str):
        """Remove a session from the pool."""
        async with self._lock:
            for provider, slots in self.slots.items():
                for i, slot in enumerate(slots):
                    if slot.id == slot_id:
                        slots.pop(i)
                        logger.info(f"Removed session {slot_id}")
                        return True
            return False
    
    async def get_slot(self, provider: str) -> Optional[TokenSlot]:
        """Get an available slot for a provider."""
        async with self._lock:
            slots = self.slots.get(provider, [])
            available = [s for s in slots if s.is_available]
            if not available:
                return None
            # Weighted random selection
            weights = [s.weight for s in available]
            total = sum(weights)
            if total == 0:
                return random.choice(available)
            r = random.uniform(0, total)
            cumsum = 0
            for s, w in zip(available, weights):
                cumsum += w
                if r <= cumsum:
                    return s
            return available[-1]
    
    async def select_provider(self, requested_model: Optional[str] = None,
                              preferred_providers: Optional[List[str]] = None
                              ) -> Optional[tuple[str, TokenSlot]]:
        """
        Select best provider+slot combination.
        Returns (provider_name, slot) or None if pool exhausted.
        """
        candidates = []
        
        # Build candidate list
        if preferred_providers:
            providers_to_check = [p for p in preferred_providers if p in PROVIDER_REGISTRY]
        elif requested_model:
            from config import MODEL_PROVIDER_MAP
            providers_to_check = MODEL_PROVIDER_MAP.get(requested_model, list(PROVIDER_REGISTRY.keys()))
        else:
            providers_to_check = list(PROVIDER_REGISTRY.keys())
        
        for pname in providers_to_check:
            slot = await self.get_slot(pname)
            if slot:
                # Check rate limit bucket
                bucket = self.buckets[pname]
                if bucket.acquire():
                    candidates.append((pname, slot, bucket.tokens))
        
        if not candidates:
            logger.warning("POOL_EXHAUSTED: No available providers")
            return None
        
        # Prioritize by: bucket fullness (more tokens = less loaded)
        candidates.sort(key=lambda x: x[2], reverse=True)
        return candidates[0][0], candidates[0][1]
    
    async def report_result(self, slot_id: str, success: bool, error_code: Optional[int] = None):
        """Report usage result to update slot state."""
        async with self._lock:
            for provider, slots in self.slots.items():
                for slot in slots:
                    if slot.id == slot_id:
                        slot.last_used = time.time()
                        if success:
                            slot.use_count += 1
                            slot.error_count = 0
                            slot.weight = min(2.0, slot.weight + 0.1)
                        else:
                            slot.error_count += 1
                            slot.weight = max(0.1, slot.weight - 0.5)
                            
                            if error_code in (401, 403):
                                slot.state = SessionState.DEAD
                                logger.warning(f"Slot {slot_id} marked DEAD (auth error {error_code})")
                            elif error_code == 429:
                                slot.state = SessionState.EXHAUSTED
                                slot.rate_limit_reset = time.time() + 300
                                logger.info(f"Slot {slot_id} rate limited, reset in 300s")
                            elif slot.error_count >= 3:
                                slot.state = SessionState.DEAD
                                logger.warning(f"Slot {slot_id} marked DEAD (3 consecutive errors)")
                        return
    
    def get_pool_status(self) -> Dict[str, Any]:
        """Get current pool status for /health endpoint."""
        status = {}
        for provider, slots in self.slots.items():
            total = len(slots)
            active = sum(1 for s in slots if s.state == SessionState.ACTIVE)
            exhausted = sum(1 for s in slots if s.state == SessionState.EXHAUSTED)
            dead = sum(1 for s in slots if s.state == SessionState.DEAD)
            total_uses = sum(s.use_count for s in slots)
            
            status[provider] = {
                "total": total,
                "active": active,
                "exhausted": exhausted,
                "dead": dead,
                "total_uses": total_uses,
                "bucket_tokens": round(self.buckets[provider].tokens, 2),
            }
        return status
    
    async def refresh_sessions(self):
        """Periodic task: mark expiring sessions, remove dead ones."""
        while True:
            await asyncio.sleep(300)  # Every 5 minutes
            async with self._lock:
                now = time.time()
                ttl = self.config.session_ttl
                buffer = self.config.session_refresh_buffer
                
                for provider, slots in self.slots.items():
                    # Mark expiring
                    for slot in slots:
                        if slot.state == SessionState.ACTIVE:
                            age = now - slot.created_at
                            if age > (ttl - buffer):
                                slot.state = SessionState.EXPIRING
                    
                    # Remove dead sessions older than 1 hour
                    self.slots[provider] = [
                        s for s in slots 
                        if not (s.state == SessionState.DEAD and (now - s.last_used) > 3600)
                    ]
            
            logger.info("Session refresh cycle completed")
