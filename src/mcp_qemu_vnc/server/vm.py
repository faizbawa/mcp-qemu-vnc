from __future__ import annotations

import asyncio
from typing import Any

from fastmcp import Context
from loguru import logger

from mcp_qemu_vnc.core.qga_client import connect_qga
from mcp_qemu_vnc.core.qmp_client import connect_qmp, qmp_execute
from mcp_qemu_vnc.core.serial_client import connect_serial
from mcp_qemu_vnc.core.session import Session, disconnect_session
from mcp_qemu_vnc.core.vnc_client import connect_vnc
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp


@mcp.tool()
async def vm_connect(
    ctx: Context,
    vnc_host: str = '',
    vnc_port: int = 5900,
    vnc_password: str | None = None,
    qmp_socket: str = '',
    serial_socket: str = '',
    qga_socket: str = '',
) -> dict[str, Any]:
    """Connect to a QEMU VM. VNC is the minimum requirement.
    QMP, serial, and guest agent are optional -- omit them for VNC-only mode.

    Args:
        vnc_host: VNC server hostname or IP.
        vnc_port: VNC port (default 5900, QEMU -vnc :N maps to 5900+N).
        vnc_password: VNC password if authentication is enabled.
        qmp_socket: QMP address -- either a Unix socket path (e.g. /tmp/qmp.sock)
            or a TCP address as host:port (e.g. 10.0.0.1:4444). Optional.
        serial_socket: Serial console address -- Unix socket path or host:port. Optional.
        qga_socket: QEMU Guest Agent address -- Unix socket path or host:port.
            Enables in-guest command execution, file I/O, and OS-aware tools. Optional.

    Returns:
        Session info with session_id for subsequent tool calls.
    """
    if not vnc_host and not qmp_socket:
        msg = 'At least vnc_host or qmp_socket must be provided'
        raise ValueError(msg)

    session = Session(
        vnc_host=vnc_host, vnc_port=vnc_port,
        qmp_socket=qmp_socket, serial_socket=serial_socket,
        qga_socket=qga_socket,
    )
    store = ctx.request_context.lifespan_context.sessions

    try:
        if vnc_host:
            session.vnc_client = await connect_vnc(vnc_host, vnc_port, password=vnc_password)
    except Exception as e:
        msg = f'VNC connection to {vnc_host}:{vnc_port} failed: {e}. Is QEMU running with -vnc :{vnc_port - 5900}?'
        raise ConnectionError(msg) from e

    try:
        if qmp_socket:
            session.qmp_client = await connect_qmp(session.qmp_address)
    except Exception as e:
        msg = (
            f'QMP connection to {qmp_socket} failed: {e}. '
            'Is QEMU running with -chardev socket,...,server=on,wait=off?'
        )
        raise ConnectionError(msg) from e

    try:
        if serial_socket:
            reader, writer = await connect_serial(session.serial_address)
            session.serial_reader = reader
            session.serial_writer = writer
    except Exception as e:
        msg = (
            f'Serial connection to {serial_socket} failed: {e}. '
            'Is QEMU running with -serial tcp:...,server=on,wait=off?'
        )
        raise ConnectionError(msg) from e

    try:
        if qga_socket:
            session.qga_client = await connect_qga(session.qga_address)
    except Exception as e:
        msg = f'Guest Agent connection to {qga_socket} failed: {e}. Is qemu-ga running inside the guest?'
        raise ConnectionError(msg) from e

    await store.add(session)
    return session.summary()


@mcp.tool()
async def vm_disconnect(ctx: Context, session_id: str) -> str:
    """Disconnect from a VM session, closing all connections (VNC, QMP, serial).

    Args:
        session_id: The session ID returned by vm_connect.
    """
    store = ctx.request_context.lifespan_context.sessions
    session = store.get(session_id)

    errors = await disconnect_session(session)
    await store.remove(session_id)

    if errors:
        return f'Session {session_id} disconnected with warnings: {"; ".join(errors)}'
    return f'Session {session_id} disconnected.'


@mcp.tool()
async def vm_list(ctx: Context) -> list[dict[str, Any]]:
    """List all active VM sessions with their connection details."""
    store = ctx.request_context.lifespan_context.sessions
    return store.list_all()


@mcp.tool()
async def vm_status(ctx: Context, session_id: str) -> dict[str, Any]:
    """Query the VM status (running, paused, etc.) via QMP.

    Args:
        session_id: The session ID returned by vm_connect.
    """
    session = get_session(ctx, session_id)
    if not session.has_qmp:
        return {'status': 'unknown', 'note': 'No QMP connection -- VNC-only session'}
    return await qmp_execute(session.qmp_client, 'query-status')


@mcp.tool()
async def vm_pause(ctx: Context, session_id: str) -> str:
    """Pause (freeze) the VM. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)
    await qmp_execute(session.qmp_client, 'stop')
    return f'VM {session_id} paused.'


@mcp.tool()
async def vm_resume(ctx: Context, session_id: str) -> str:
    """Resume a paused VM. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)
    await qmp_execute(session.qmp_client, 'cont')
    return f'VM {session_id} resumed.'


@mcp.tool()
async def vm_reset(ctx: Context, session_id: str) -> str:
    """Hard reset the VM (like pressing the reset button). Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)
    await qmp_execute(session.qmp_client, 'system_reset')
    return f'VM {session_id} reset.'


@mcp.tool()
async def vm_boot_from_media(
    ctx: Context,
    session_id: str,
    key: str = 'ret',
    spam_count: int = 15,
    spam_interval: float = 0.3,
    pre_delay: float = 1.0,
) -> str:
    """Reset the VM and immediately spam a key to catch "Press any key to boot
    from CD or DVD..." prompts.  Requires both QMP (for reset) and VNC (for
    key presses).

    Args:
        session_id: The session ID returned by vm_connect.
        key: QMP key name to send (default "ret" for Enter).
        spam_count: Number of times to send the key (default 15).
        spam_interval: Seconds between key presses (default 0.3).
        pre_delay: Seconds to wait after reset before starting key spam (default 1.0).

    Returns:
        Status message.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    await qmp_execute(session.qmp_client, 'system_reset')
    await asyncio.sleep(pre_delay)

    qmp_keys = [{'type': 'qcode', 'data': key}]
    sent = 0
    for i in range(spam_count):
        try:
            await qmp_execute(session.qmp_client, 'send-key', {'keys': qmp_keys, 'hold-time': 100})
            sent += 1
        except Exception as e:  # noqa: BLE001
            logger.debug(f'boot-from-media key spam #{i} failed: {e}')
        if i < spam_count - 1:
            await asyncio.sleep(spam_interval)

    duration = spam_count * spam_interval
    return f'VM {session_id} reset and sent "{key}" {sent}/{spam_count} times over {duration:.1f}s.'
