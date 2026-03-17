from __future__ import annotations

from fastmcp import Context

from mcp_qemu_vnc.core.serial_client import read_serial, write_serial
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_serial


@mcp.tool()
async def serial_read(ctx: Context, session_id: str, max_bytes: int = 8192, timeout: float = 2.0) -> str:
    """Read available output from the VM's serial console. Useful for boot logs,
    kernel messages, and guest console output on Linux VMs.

    Args:
        session_id: The session ID returned by vm_connect.
        max_bytes: Maximum bytes to read (default 8192).
        timeout: Seconds to wait for data (default 2.0).

    Returns:
        Text output from the serial console, or empty string if no data.
    """
    session = get_session(ctx, session_id)
    require_serial(session)

    return await read_serial(session.serial_reader, max_bytes=max_bytes, timeout=timeout)


@mcp.tool()
async def serial_send(ctx: Context, session_id: str, data: str, newline: bool = True) -> str:
    """Send data to the VM's serial console. Use this to send commands to
    a Linux guest's serial console (ttyS0).

    Args:
        session_id: The session ID returned by vm_connect.
        data: Text to send to the serial console.
        newline: Whether to append a newline after the data (default True).

    Returns:
        Confirmation message.
    """
    session = get_session(ctx, session_id)
    require_serial(session)

    payload = data + '\n' if newline else data
    await write_serial(session.serial_writer, payload)
    return f'Sent {len(payload)} bytes to serial console.'
