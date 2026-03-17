from __future__ import annotations

import asyncio
from typing import Any

from loguru import logger
from qemu.qmp import QMPClient


async def connect_qmp(address: str | tuple[str, int]) -> QMPClient:
    """Connect to a QEMU QMP endpoint and negotiate capabilities.

    Args:
        address: Unix socket path (str) or TCP address as (host, port) tuple.
    """
    qmp = QMPClient('mcp-qemu-vnc')
    logger.info(f'Connecting to QMP: {address}')
    await qmp.connect(address)
    logger.info('QMP connection established')
    return qmp


async def disconnect_qmp(qmp: QMPClient) -> None:
    """Gracefully disconnect from QMP."""
    try:
        await qmp.disconnect()
        logger.info('QMP disconnected')
    except Exception as e:  # noqa: BLE001
        logger.warning(f'QMP disconnect error: {e}')


async def qmp_execute(qmp: QMPClient, command: str, arguments: dict[str, Any] | None = None) -> Any:
    """Execute a QMP command and return the result."""
    logger.debug(f'QMP execute: {command} {arguments or {}}')
    result = await qmp.execute(command, arguments or {})
    return result


async def qmp_hmp(qmp: QMPClient, command: str) -> str:
    """Execute a human monitor command via QMP and return the text output."""
    result = await qmp.execute('human-monitor-command', {'command-line': command})
    return str(result)


# ---------------------------------------------------------------------------
# QMP input-send-event helpers
# ---------------------------------------------------------------------------

async def qmp_send_mouse_move(qmp: QMPClient, x: int, y: int, *, absolute: bool = True) -> None:
    """Move the mouse via QMP input-send-event."""
    axis_type = 'abs' if absolute else 'rel'
    events = [
        {'type': axis_type, 'data': {'axis': 'x', 'value': x}},
        {'type': axis_type, 'data': {'axis': 'y', 'value': y}},
    ]
    await qmp_execute(qmp, 'input-send-event', {'events': events})


async def qmp_send_button(qmp: QMPClient, button: str = 'left', *, down: bool = True) -> None:
    """Press or release a mouse button via QMP input-send-event."""
    events = [{'type': 'btn', 'data': {'down': down, 'button': button}}]
    await qmp_execute(qmp, 'input-send-event', {'events': events})


async def qmp_send_click(
    qmp: QMPClient, x: int, y: int, button: str = 'left', *, pause: float = 0.05,
) -> None:
    """Move to (x, y) then press+release a mouse button via QMP."""
    await qmp_send_mouse_move(qmp, x, y)
    await asyncio.sleep(pause)
    await qmp_send_button(qmp, button, down=True)
    await asyncio.sleep(pause)
    await qmp_send_button(qmp, button, down=False)
