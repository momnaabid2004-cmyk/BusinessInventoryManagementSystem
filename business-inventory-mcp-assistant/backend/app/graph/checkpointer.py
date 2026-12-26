"""Conversation persistence, in its own SQLite file (separate from business data)."""
from contextlib import asynccontextmanager

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from app.core.config import get_settings


@asynccontextmanager
async def open_checkpointer():
    settings = get_settings()
    path = settings.resolve_path(settings.checkpoint_db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    async with AsyncSqliteSaver.from_conn_string(str(path)) as saver:
        yield saver
