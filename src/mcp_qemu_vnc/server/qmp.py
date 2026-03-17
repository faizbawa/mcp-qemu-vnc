from __future__ import annotations

from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_execute, qmp_hmp
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp


@mcp.tool()
async def qmp_raw(ctx: Context, session_id: str, command: str, arguments: dict[str, Any] | None = None) -> Any:
    """Execute an arbitrary QMP command. Use this for any QEMU monitor command
    not covered by the other tools, including VM queries. Requires QMP connection.

    Common query commands (pass as `command` with no arguments):
        "query-pci", "query-block", "query-cpus-fast", "query-status",
        "query-memory-size-summary", "query-vnc", "query-chardev",
        "query-version", "query-kvm", "query-machines".

    Args:
        session_id: The session ID returned by vm_connect.
        command: QMP command name (e.g. "query-version", "balloon", "migrate").
        arguments: Optional dict of command arguments.

    Returns:
        Raw QMP response.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    return await qmp_execute(session.qmp_client, command, arguments)


@mcp.tool()
async def qmp_hmp_command(ctx: Context, session_id: str, command: str) -> str:
    """Execute a human monitor (HMP) command via QMP. Useful for commands that
    don't have a direct QMP equivalent. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        command: HMP command string (e.g. "info registers", "info mtree", "info qtree").

    Returns:
        Text output from the HMP command.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    return await qmp_hmp(session.qmp_client, command)
