import asyncio

from typing import Literal
from collections.abc import Iterable, MutableMapping
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import make_url, Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from alembic.operations.ops import MigrationScript
from alembic.runtime.migration import MigrationContext

from core.settings import settings
from core.models._sqlmodel import SQLModel

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = SQLModel.metadata


async def main() -> None:
    """Run migrations in "online" mode."""

    def process_revision_directives(
        context: MigrationContext,
        revision: str | Iterable[str | None] | Iterable[str],
        directives: list[MigrationScript],
    ) -> None:
        if getattr(config.cmd_opts, "autogenerate", False):
            script = directives[0]

            if script.upgrade_ops.is_empty():
                directives[:] = []

    def include_name(
        name: str | None,
        type_: str,
        parent_names: MutableMapping[
            Literal[
                "schema_name",
                "table_name",
                "schema_qualified_table_name",
            ],
            str | None,
        ],
    ) -> bool:
        return type_ != "table" or name in target_metadata.tables

    def do_run_migrations(conn: Connection) -> None:
        context.configure(
            connection=conn,
            target_metadata=target_metadata,
            process_revision_directives=process_revision_directives,
            compare_type=True,
            render_as_batch=True,
            version_table="alembic_version_npa",
            include_name=include_name
        )

        with context.begin_transaction():
            context.run_migrations()

    url = make_url(settings().pg_url.unicode_string())

    engine = create_async_engine(
        url=url,
        _coerce_config=True,
        pool_pre_ping=True,
        poolclass=pool.NullPool,
    )

    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)

asyncio.run(main())
