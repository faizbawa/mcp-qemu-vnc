"""Shared fixtures for mcp-qemu-vnc tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock

import pytest

from mcp_qemu_vnc.core.session import Session, SessionStore

# ---------------------------------------------------------------------------
# Fake clients for testing without real connections
# ---------------------------------------------------------------------------


@dataclass
class FakeVNC:
    """Minimal stand-in for VNCConnection."""

    video: Any = None
    keyboard: Any = None
    mouse: Any = None
    clipboard: Any = None
    disconnected: bool = False

    async def disconnect(self) -> None:
        self.disconnected = True


@dataclass
class FakeQGA:
    """Minimal stand-in for QGAClient."""

    disconnected: bool = False

    async def disconnect(self) -> None:
        self.disconnected = True


class FakeQMP:
    """Minimal stand-in for QMPClient."""

    def __init__(self) -> None:
        self.disconnected = False

    async def disconnect(self) -> None:
        self.disconnected = True


class FakeSerialWriter:
    """Minimal stand-in for asyncio.StreamWriter."""

    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True

    async def wait_closed(self) -> None:
        pass

    def is_closing(self) -> bool:
        return self.closed


# ---------------------------------------------------------------------------
# Session fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def session() -> Session:
    """A bare session with no connections."""
    return Session()


@pytest.fixture
def vnc_session() -> Session:
    """Session with a fake VNC client attached."""
    s = Session(vnc_host='localhost', vnc_port=5900)
    s.vnc_client = FakeVNC()
    return s


@pytest.fixture
def qmp_session() -> Session:
    """Session with a fake QMP client attached."""
    s = Session(qmp_socket='/tmp/qmp.sock')
    s.qmp_client = FakeQMP()
    return s


@pytest.fixture
def qga_session() -> Session:
    """Session with a fake QGA client attached."""
    s = Session(qga_socket='/tmp/qga.sock')
    s.qga_client = FakeQGA()
    return s


@pytest.fixture
def full_session() -> Session:
    """Session with all four channel types attached."""
    s = Session(
        vnc_host='localhost', vnc_port=5900,
        qmp_socket='/tmp/qmp.sock',
        serial_socket='/tmp/serial.sock',
        qga_socket='/tmp/qga.sock',
    )
    s.vnc_client = FakeVNC()
    s.qmp_client = FakeQMP()
    s.serial_reader = AsyncMock()
    s.serial_writer = FakeSerialWriter()
    s.qga_client = FakeQGA()
    return s


@pytest.fixture
async def store() -> SessionStore:
    """An empty SessionStore."""
    return SessionStore()
