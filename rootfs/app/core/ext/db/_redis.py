import asyncio

from typing import AsyncGenerator
from contextlib import asynccontextmanager
from uuid import uuid7

from redis.asyncio import Redis, ConnectionPool
from redis.exceptions import LockError

from core.contracts import SingletonMeta
from core.settings import settings


class redis(
    Redis,
    metaclass=SingletonMeta | type(Redis),
):
    def __init__(self) -> None:
        """Initialize the Redis instance."""

        super().__init__(
            connection_pool=ConnectionPool.from_url(
                str(settings().redis_url),
                decode_responses=True,
                protocol=3,
                socket_connect_timeout=3,
                socket_timeout=5,
                health_check_interval=30,
            ),
        )

        # Register a Lua scripts.
        self._release_script = self.register_script(
            """
            if redis.call("GET", KEYS[1]) == ARGV[1] then
                return redis.call("DEL", KEYS[1])
            else
                return 0
            end
            """
        )
        self._renew_script = self.register_script(
            """
            if redis.call("GET", KEYS[1]) == ARGV[1] then
                return redis.call("EXPIRE", KEYS[1], ARGV[2])
            else
                return 0
            end
            """
        )

    @asynccontextmanager
    async def alock(
        self,
        lockname: str,
        wait: bool = False,
    ) -> AsyncGenerator[str, None]:
        """
        Acquire a distributed lock(with optional wait) and ensure safe release.

        Args:
            lockname(str): The name of the lock to acquire.
            wait(bool): If False, raise `LockError` immediately when the lock is held.

        Yields:
            str: A unique identifier for the lock holder.
        """

        # Build the Redis key under which the lock will be stored.
        lock_key = f"lock:{lockname}"
        # Generate a unique identifier for this lock acquisition attempt.
        token = str(uuid7())

        ttl = 5

        while not await self.set(lock_key, token, nx=True, ex=ttl):
            if not wait:
                raise LockError(f"Unable to acquire lock: {lockname}")

            await asyncio.sleep(0.5)

        renew_interval = ttl / 3

        async def _watchdog() -> None:
            try:
                while bool(
                    await self._renew_script(
                        keys=(lock_key,),
                        args=(token, ttl,)
                    )
                ):
                    await asyncio.sleep(renew_interval)
            except asyncio.CancelledError:
                ...

        watchdog_task = asyncio.create_task(_watchdog())

        try:
            yield token
        finally:
            watchdog_task.cancel()
            await self._release_script(keys=(lock_key,), args=(token,))
