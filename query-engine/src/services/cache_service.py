"""Redis cache service for frequent query results."""

import hashlib
import json
import logging
from typing import Any, Dict, Optional

import redis.asyncio as redis

logger = logging.getLogger(__name__)


class CacheService:
    """Async Redis cache service with automatic TTL management."""

    _instance: Optional["CacheService"] = None

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        db: int = 0,
        default_ttl: int = 300,
    ):
        """Initialize cache service.

        Args:
            host: Redis hostname
            port: Redis port
            db: Redis database number
            default_ttl: Default cache TTL in seconds
        """
        self.host = host
        self.port = port
        self.db = db
        self.default_ttl = default_ttl
        self._client: Optional[redis.Redis] = None

    @classmethod
    def get_instance(cls, **kwargs) -> "CacheService":
        """Get singleton instance."""
        if cls._instance is None:
            cls._instance = cls(**kwargs)
        return cls._instance

    async def connect(self) -> None:
        """Connect to Redis."""
        if self._client is not None:
            return

        logger.info(f"Connecting to Redis at {self.host}:{self.port}")
        self._client = redis.Redis(
            host=self.host,
            port=self.port,
            db=self.db,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=30,
        )
        await self._client.ping()
        logger.info("Connected to Redis successfully")

    async def close(self) -> None:
        """Close Redis connection."""
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.info("Redis connection closed")

    @staticmethod
    def _generate_key(prefix: str, params: Dict[str, Any]) -> str:
        """Generate cache key from parameters.

        Args:
            prefix: Key prefix for namespace
            params: Parameters to hash

        Returns:
            Cache key string
        """
        sorted_params = json.dumps(params, sort_keys=True)
        params_hash = hashlib.md5(sorted_params.encode()).hexdigest()
        return f"{prefix}:{params_hash}"

    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        if self._client is None:
            await self.connect()
        assert self._client is not None

        try:
            value = await self._client.get(key)
            if value is not None:
                return json.loads(value)
        except Exception as e:
            logger.warning(f"Cache get error for key {key}: {e}")

        return None

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> None:
        """Set a value in cache.

        Args:
            key: Cache key
            value: Value to cache (must be JSON serializable)
            ttl: Optional TTL in seconds
        """
        if self._client is None:
            await self.connect()
        assert self._client is not None

        try:
            serialized = json.dumps(value)
            await self._client.set(key, serialized, ex=ttl or self.default_ttl)
        except Exception as e:
            logger.warning(f"Cache set error for key {key}: {e}")

    async def delete(self, key: str) -> None:
        """Delete a key from cache.

        Args:
            key: Cache key
        """
        if self._client is None:
            await self.connect()
        assert self._client is not None

        try:
            await self._client.delete(key)
        except Exception as e:
            logger.warning(f"Cache delete error for key {key}: {e}")

    async def delete_pattern(self, pattern: str) -> None:
        """Delete all keys matching a pattern.

        Args:
            pattern: Key pattern (supports wildcards)
        """
        if self._client is None:
            await self.connect()
        assert self._client is not None

        try:
            async for key in self._client.scan_iter(match=pattern):
                await self._client.delete(key)
        except Exception as e:
            logger.warning(f"Cache delete pattern error for {pattern}: {e}")

    async def get_or_set(
        self,
        key: str,
        func,
        ttl: Optional[int] = None,
        *args,
        **kwargs,
    ) -> Any:
        """Get cached value or compute and cache.

        Args:
            key: Cache key
            func: Function to compute value if not cached
            ttl: Optional TTL in seconds
            *args: Positional args for func
            **kwargs: Keyword args for func

        Returns:
            Cached or computed value
        """
        cached = await self.get(key)
        if cached is not None:
            return cached

        value = await func(*args, **kwargs)
        await self.set(key, value, ttl)
        return value

    async def cache_query(
        self,
        prefix: str,
        params: Dict[str, Any],
        func,
        ttl: Optional[int] = None,
        *args,
        **kwargs,
    ) -> Any:
        """Cache a database query result.

        Args:
            prefix: Key prefix
            params: Query parameters for key generation
            func: Query function
            ttl: Optional TTL
            *args: Function args
            **kwargs: Function kwargs

        Returns:
            Query result
        """
        key = self._generate_key(prefix, params)
        return await self.get_or_set(key, func, ttl, *args, **kwargs)

    async def invalidate_sample_cache(self, sample_id: str) -> None:
        """Invalidate all cache entries for a sample.

        Args:
            sample_id: Sample UUID
        """
        pattern = f"*:{sample_id}:*"
        await self.delete_pattern(pattern)
        logger.info(f"Invalidated cache for sample {sample_id}")

    async def clear_all(self) -> None:
        """Clear all cache entries."""
        if self._client is None:
            await self.connect()
        assert self._client is not None

        try:
            await self._client.flushdb()
            logger.info("Cleared all cache entries")
        except Exception as e:
            logger.warning(f"Cache clear error: {e}")
