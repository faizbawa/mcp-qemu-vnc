"""Shared helper functions for MCP tool handlers."""

from __future__ import annotations

from typing import Any

from mcp_qemu_vnc.core.session import Session


def get_session(ctx: Any, session_id: str) -> Session:
    """Retrieve a session from the lifespan context."""
    return ctx.request_context.lifespan_context.sessions.get(session_id)


def require_vnc(session: Session) -> None:
    """Raise if the session has no VNC connection."""
    if not session.has_vnc:
        msg = (
            'No VNC connection for this session. '
            'Reconnect with vnc_host to enable visual tools.'
        )
        raise RuntimeError(msg)


def require_qmp(session: Session) -> None:
    """Raise if the session has no QMP connection."""
    if not session.has_qmp:
        msg = (
            'No QMP connection for this session. '
            'Reconnect with qmp_socket to enable VM control.'
        )
        raise RuntimeError(msg)


def require_qga(session: Session) -> None:
    """Raise if the session has no Guest Agent connection."""
    if not session.has_qga:
        msg = (
            'No Guest Agent connection for this session. '
            'Reconnect with qga_socket to enable guest tools.'
        )
        raise RuntimeError(msg)


def require_serial(session: Session) -> None:
    """Raise if the session has no serial connection."""
    if not session.has_serial:
        msg = (
            'No serial console connection for this session. '
            'Reconnect with serial_socket to enable serial tools.'
        )
        raise RuntimeError(msg)
