"""Tests for server/helpers.py -- session retrieval and capability guards."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from mcp_qemu_vnc.core.session import Session, SessionStore
from mcp_qemu_vnc.server.helpers import (
    get_session,
    require_qga,
    require_qmp,
    require_serial,
    require_vnc,
)


def _make_ctx(store: SessionStore) -> Any:
    """Build a minimal Context-like object wrapping a SessionStore."""
    return SimpleNamespace(
        request_context=SimpleNamespace(
            lifespan_context=SimpleNamespace(sessions=store),
        ),
    )


@pytest.mark.asyncio
async def test_get_session_returns_session():
    store = SessionStore()
    session = Session()
    await store.add(session)
    ctx = _make_ctx(store)
    assert get_session(ctx, session.session_id) is session


@pytest.mark.asyncio
async def test_get_session_missing_raises():
    store = SessionStore()
    ctx = _make_ctx(store)
    with pytest.raises(ValueError, match='Session not found'):
        get_session(ctx, 'nonexistent')


def test_require_vnc_passes(vnc_session: Session):
    require_vnc(vnc_session)


def test_require_vnc_fails(session: Session):
    with pytest.raises(RuntimeError, match='No VNC connection'):
        require_vnc(session)


def test_require_qmp_passes(qmp_session: Session):
    require_qmp(qmp_session)


def test_require_qmp_fails(session: Session):
    with pytest.raises(RuntimeError, match='No QMP connection'):
        require_qmp(session)


def test_require_qga_passes(qga_session: Session):
    require_qga(qga_session)


def test_require_qga_fails(session: Session):
    with pytest.raises(RuntimeError, match='No Guest Agent connection'):
        require_qga(session)


def test_require_serial_passes():
    s = Session(serial_socket='/tmp/serial.sock')
    s.serial_reader = object()
    require_serial(s)


def test_require_serial_fails(session: Session):
    with pytest.raises(RuntimeError, match='No serial console connection'):
        require_serial(session)
