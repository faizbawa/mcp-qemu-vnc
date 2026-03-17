from __future__ import annotations

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_hmp
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp


async def _snapshot_hmp(ctx: Context, session_id: str, command: str, verb: str, name: str) -> str:
    """Run a snapshot HMP command and format the result."""
    session = get_session(ctx, session_id)
    require_qmp(session)
    result = await qmp_hmp(session.qmp_client, f'{command} {name}')
    if result.strip():
        return f'Snapshot "{name}" {verb}. Output: {result.strip()}'
    return f'Snapshot "{name}" {verb}.'


@mcp.tool()
async def vm_snapshot_create(ctx: Context, session_id: str, name: str) -> str:
    """Create a VM snapshot. Saves full VM state (RAM, devices, disk) so you
    can restore to this exact point later. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        name: Name for the snapshot (e.g. "pre-hotplug", "clean-install").
    """
    return await _snapshot_hmp(ctx, session_id, 'savevm', 'created', name)


@mcp.tool()
async def vm_snapshot_restore(ctx: Context, session_id: str, name: str) -> str:
    """Restore a VM snapshot. Resets the VM to the exact state when the
    snapshot was taken. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        name: Name of the snapshot to restore.
    """
    return await _snapshot_hmp(ctx, session_id, 'loadvm', 'restored', name)


@mcp.tool()
async def vm_snapshot_delete(ctx: Context, session_id: str, name: str) -> str:
    """Delete a VM snapshot. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        name: Name of the snapshot to delete.
    """
    return await _snapshot_hmp(ctx, session_id, 'delvm', 'deleted', name)


@mcp.tool()
async def vm_snapshot_list(ctx: Context, session_id: str) -> str:
    """List all VM snapshots. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Text table of snapshots with IDs, names, sizes, and dates.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)
    result = await qmp_hmp(session.qmp_client, 'info snapshots')
    return result if result.strip() else 'No snapshots found.'
