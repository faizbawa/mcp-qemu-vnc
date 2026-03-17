from __future__ import annotations

from fastmcp import Context

from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_vnc


@mcp.tool()
async def vnc_get_clipboard(ctx: Context, session_id: str) -> str:
    """Read the remote VM's clipboard content via VNC.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Clipboard text content, or a message if clipboard is empty/unavailable.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    cb = session.vnc_client.clipboard
    if cb is None:
        return '(clipboard not supported by VNC server)'
    return cb.text or '(clipboard empty)'


@mcp.tool()
async def vnc_set_clipboard(ctx: Context, session_id: str, text: str) -> str:
    """Write text to the remote VM's clipboard via VNC.

    Args:
        session_id: The session ID returned by vm_connect.
        text: Text to place on the VM's clipboard.

    Returns:
        Confirmation message.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    cb = session.vnc_client.clipboard
    if cb is None:
        return 'Clipboard write not supported by this VNC server.'
    cb.write(text)
    return f'Set clipboard to {len(text)} characters.'
