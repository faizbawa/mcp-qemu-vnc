"""Guest Agent MCP tools -- execute commands and manage files inside the VM.

These tools require the QEMU Guest Agent (qemu-ga) to be installed and running
inside the guest OS, and a ``qga_socket`` to be provided when connecting
via ``vm_connect``.
"""

from __future__ import annotations

from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qga


@mcp.tool()
async def guest_ping(ctx: Context, session_id: str) -> dict[str, Any]:
    """Check if the QEMU Guest Agent is responsive inside the VM.

    If this returns alive=false, the guest agent may not be installed,
    the VM may be crashed, or the virtio-serial channel is not configured.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Dict with 'alive' boolean and optionally 'info' with agent version/commands.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    alive = await session.qga_client.ping()
    result: dict[str, Any] = {'alive': alive}
    if alive:
        try:
            result['info'] = await session.qga_client.get_info()
        except Exception:  # noqa: BLE001
            result['info'] = 'Failed to retrieve agent info'
    return result


@mcp.tool()
async def guest_exec(
    ctx: Context,
    session_id: str,
    command: str,
    guest_os: str = 'linux',
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Execute a shell command inside the guest VM via the QEMU Guest Agent.

    For Linux: runs via ``/bin/bash -c '<command>'``
    For Windows: runs via ``powershell.exe -NoProfile -Command '<command>'``

    Args:
        session_id: The session ID returned by vm_connect.
        command: Shell command string to execute inside the guest.
        guest_os: 'linux' or 'windows' (selects the shell interpreter).
        timeout: Maximum seconds to wait for the command to finish.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    return await session.qga_client.exec_shell(command, guest_os=guest_os, timeout=timeout)


@mcp.tool()
async def guest_file_read(
    ctx: Context,
    session_id: str,
    guest_path: str,
) -> dict[str, Any]:
    """Read a file from inside the guest VM via the QEMU Guest Agent.

    Args:
        session_id: The session ID returned by vm_connect.
        guest_path: Absolute file path inside the guest
            (e.g. '/var/log/messages' or 'C:\\\\Windows\\\\PFRO.log').

    Returns:
        Dict with 'path', 'size', and 'content'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    content = await session.qga_client.file_read(guest_path)
    return {'path': guest_path, 'size': len(content), 'content': content}


@mcp.tool()
async def guest_file_write(
    ctx: Context,
    session_id: str,
    guest_path: str,
    content: str,
) -> dict[str, Any]:
    """Write content to a file inside the guest VM via the QEMU Guest Agent.

    Args:
        session_id: The session ID returned by vm_connect.
        guest_path: Absolute file path inside the guest.
        content: Text content to write.

    Returns:
        Dict with 'path' and 'bytes_written'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    written = await session.qga_client.file_write(guest_path, content)
    return {'path': guest_path, 'bytes_written': written}


@mcp.tool()
async def guest_network(ctx: Context, session_id: str) -> dict[str, Any]:
    """Get network interface information from inside the guest VM.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Dict with 'interfaces' list containing name, IP addresses, MAC, etc.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    interfaces = await session.qga_client.get_network_interfaces()
    return {'interfaces': interfaces}
