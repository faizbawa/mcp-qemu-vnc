from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from loguru import logger

from mcp_qemu_vnc.core.session import SessionStore, disconnect_session

if TYPE_CHECKING:
    from fastmcp import FastMCP


@dataclass
class LifespanContext:
    sessions: SessionStore


@asynccontextmanager
async def lifespan(app: FastMCP) -> AsyncIterator[LifespanContext]:
    ctx = LifespanContext(sessions=SessionStore())
    try:
        yield ctx
    finally:
        for info in ctx.sessions.list_all():
            sid = info['session_id']
            session = ctx.sessions.get(sid)
            await disconnect_session(session)
            logger.debug(f'Cleaned up session {sid}')
