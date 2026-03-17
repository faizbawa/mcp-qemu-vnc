from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from loguru import logger

from mcp_qemu_vnc.core.qga_client import disconnect_qga
from mcp_qemu_vnc.core.qmp_client import disconnect_qmp
from mcp_qemu_vnc.core.serial_client import disconnect_serial
from mcp_qemu_vnc.core.vnc_client import disconnect_vnc

if TYPE_CHECKING:
    from qemu.qmp import QMPClient

    from mcp_qemu_vnc.core.qga_client import QGAClient
    from mcp_qemu_vnc.core.vnc_client import VNCConnection


def _parse_address(value: str) -> str | tuple[str, int]:
    """Parse an address string into a Unix path or (host, port) tuple.

    TCP format: ``host:port``  (port must be numeric).
    Anything else (including paths with ``/``) is treated as a Unix socket path.
    """
    if not value:
        return value
    if '/' not in value and ':' in value:
        host, _, port_str = value.rpartition(':')
        if port_str.isdigit():
            return (host, int(port_str))
    return value


@dataclass
class Session:
    """Represents a connection to a QEMU VM via QMP, VNC, and optionally serial and guest agent."""

    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    vnc_host: str = ''
    vnc_port: int = 5900
    qmp_socket: str = ''
    serial_socket: str = ''
    qga_socket: str = ''

    vnc_client: VNCConnection | None = field(default=None, repr=False)
    qmp_client: QMPClient | None = field(default=None, repr=False)
    serial_reader: asyncio.StreamReader | None = field(default=None, repr=False)
    serial_writer: asyncio.StreamWriter | None = field(default=None, repr=False)
    qga_client: QGAClient | None = field(default=None, repr=False)

    @property
    def has_qmp(self) -> bool:
        return self.qmp_client is not None

    @property
    def has_vnc(self) -> bool:
        return self.vnc_client is not None

    @property
    def has_serial(self) -> bool:
        return self.serial_reader is not None

    @property
    def has_qga(self) -> bool:
        return self.qga_client is not None

    @property
    def qmp_address(self) -> str | tuple[str, int]:
        """Parsed QMP address (Unix path or TCP tuple)."""
        return _parse_address(self.qmp_socket)

    @property
    def serial_address(self) -> str | tuple[str, int]:
        """Parsed serial address (Unix path or TCP tuple)."""
        return _parse_address(self.serial_socket)

    @property
    def qga_address(self) -> str | tuple[str, int]:
        """Parsed QGA address (Unix path or TCP tuple)."""
        return _parse_address(self.qga_socket)

    def summary(self) -> dict[str, Any]:
        return {
            'session_id': self.session_id,
            'vnc': f'{self.vnc_host}:{self.vnc_port}' if self.has_vnc else 'not connected',
            'qmp': self.qmp_socket if self.has_qmp else 'not connected',
            'serial': self.serial_socket if self.has_serial else 'not connected',
            'qga': self.qga_socket if self.has_qga else 'not connected',
        }


class SessionStore:
    """Async-safe store for active VM sessions.

    Uses an asyncio.Lock to guard mutations from concurrent tool calls.
    Read-only access (get, list_all, __len__) is safe without the lock in
    single-threaded asyncio, but we hold it for mutations to prevent
    races during connect/disconnect.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._lock = asyncio.Lock()

    async def add(self, session: Session) -> None:
        async with self._lock:
            self._sessions[session.session_id] = session

    def get(self, session_id: str) -> Session:
        session = self._sessions.get(session_id)
        if session is None:
            available = ', '.join(self._sessions.keys()) or 'none'
            msg = f'Session not found: {session_id}. Active sessions: {available}. Use vm_list to see details.'
            raise ValueError(msg)
        return session

    async def remove(self, session_id: str) -> Session | None:
        async with self._lock:
            return self._sessions.pop(session_id, None)

    def list_all(self) -> list[dict[str, Any]]:
        return [s.summary() for s in self._sessions.values()]

    def __len__(self) -> int:
        return len(self._sessions)


async def disconnect_session(session: Session) -> list[str]:
    """Gracefully close all connections on a session.

    Returns a list of warning strings for any channel that failed to disconnect.
    """
    errors: list[str] = []

    if session.has_vnc:
        try:
            await disconnect_vnc(session.vnc_client)
        except Exception as e:  # noqa: BLE001
            errors.append(f'VNC: {e}')

    if session.has_qmp:
        try:
            await disconnect_qmp(session.qmp_client)
        except Exception as e:  # noqa: BLE001
            errors.append(f'QMP: {e}')

    if session.has_serial and session.serial_writer:
        try:
            await disconnect_serial(session.serial_writer)
        except Exception as e:  # noqa: BLE001
            errors.append(f'Serial: {e}')

    if session.has_qga:
        try:
            await disconnect_qga(session.qga_client)
        except Exception as e:  # noqa: BLE001
            errors.append(f'QGA: {e}')

    if errors:
        logger.warning(f'Session {session.session_id} disconnect warnings: {"; ".join(errors)}')

    return errors
