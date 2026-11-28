from typing import Self, Any

from asyncio import current_task

from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    async_scoped_session,
    AsyncSession
)

from core.contracts import SingletonMeta
from core.settings import settings


class postgres(
    async_scoped_session[AsyncSession],
    metaclass=SingletonMeta | type(async_scoped_session),
):
    def __init__(
        self,
        pool_size: int = 5,
        max_overflow: int = 15,
        /
    ) -> None:
        """Initializes the SQLAlchemy engine."""
        defbind = create_async_engine(
            url=make_url(settings().pg_url.unicode_string()),
            _coerce_config=True,
            pool_pre_ping=True,
            pool_recycle=300,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_use_lifo=True,
            connect_args={
                "timeout": 10,
                "command_timeout": 30,
            },
        )

        super().__init__(
            session_factory=async_sessionmaker(
                bind=defbind,
                sync_session_class=sessionmaker(),
                expire_on_commit=False,
            ),
            scopefunc=current_task,
        )

    async def __aenter__(self) -> Self:
        """Enter the asynchronous context manager."""
        return self

    async def __aexit__(self, *_: Any) -> None:
        """Exit the asynchronous context manager, ensuring the session is properly closed."""
        await self.remove()
