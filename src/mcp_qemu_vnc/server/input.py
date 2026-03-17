from __future__ import annotations

import asyncio
from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_execute, qmp_send_click, qmp_send_mouse_move
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp, require_vnc


@mcp.tool()
async def vnc_type_text(ctx: Context, session_id: str, text: str) -> str:
    """Type a string of text on the VM via VNC keyboard input.

    Args:
        session_id: The session ID returned by vm_connect.
        text: The text to type.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.keyboard.write(text)
    return f'Typed {len(text)} characters.'


@mcp.tool()
async def vnc_press_key(ctx: Context, session_id: str, key: str) -> str:
    """Press a single key on the VM (e.g. Enter, Escape, Tab, F2, Up, Down, Space).

    Args:
        session_id: The session ID returned by vm_connect.
        key: Key name (e.g. "Enter", "Escape", "Tab", "F2", "BackSpace", "Delete").
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.keyboard.press(key)
    return f'Pressed {key}.'


@mcp.tool()
async def vnc_key_combo(ctx: Context, session_id: str, keys: list[str]) -> str:
    """Press a key combination on the VM (e.g. ["Ctrl", "c"] or ["Alt", "F4"]).

    Args:
        session_id: The session ID returned by vm_connect.
        keys: List of key names to press simultaneously (e.g. ["Ctrl", "Alt", "Delete"]).
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.keyboard.press(*keys)
    return f'Pressed {"+".join(keys)}.'


@mcp.tool()
async def vm_send_key(ctx: Context, session_id: str, keys: list[str], hold_ms: int = 100) -> str:
    """Send key events via QMP send-key. Works even before OS boots (BIOS/UEFI level).
    Use this for Ctrl+Alt+Delete, BIOS keypresses, and boot menu navigation.

    Args:
        session_id: The session ID returned by vm_connect.
        keys: List of QMP key names (e.g. ["ctrl", "alt", "delete"], ["ret"], ["f2"]).
        hold_ms: How long to hold the keys in milliseconds (default 100).
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    qmp_keys = [{'type': 'qcode', 'data': k} for k in keys]
    await qmp_execute(session.qmp_client, 'send-key', {'keys': qmp_keys, 'hold-time': hold_ms})
    return f'Sent keys via QMP: {"+".join(keys)}.'


@mcp.tool()
async def vnc_click(
    ctx: Context,
    session_id: str,
    x: int,
    y: int,
    button: str = 'left',
) -> str:
    """Click at coordinates on the VM display.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate to click.
        y: Y coordinate to click.
        button: Mouse button - "left", "right", or "middle" (default "left").
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.mouse.move(x, y)
    await asyncio.sleep(0.05)

    if button == 'right':
        session.vnc_client.mouse.right_click()
    else:
        session.vnc_client.mouse.click()

    return f'Clicked {button} at ({x}, {y}).'


@mcp.tool()
async def vnc_double_click(ctx: Context, session_id: str, x: int, y: int) -> str:
    """Double-click at coordinates on the VM display.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate to double-click.
        y: Y coordinate to double-click.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.mouse.move(x, y)
    await asyncio.sleep(0.05)
    session.vnc_client.mouse.click()
    await asyncio.sleep(0.08)
    session.vnc_client.mouse.click()
    return f'Double-clicked at ({x}, {y}).'


@mcp.tool()
async def vnc_move(ctx: Context, session_id: str, x: int, y: int) -> str:
    """Move the mouse cursor to coordinates on the VM display.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate.
        y: Y coordinate.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    session.vnc_client.mouse.move(x, y)
    return f'Moved cursor to ({x}, {y}).'


@mcp.tool()
async def vnc_scroll(ctx: Context, session_id: str, direction: str = 'down', clicks: int = 3) -> str:
    """Scroll the mouse wheel on the VM display.

    Args:
        session_id: The session ID returned by vm_connect.
        direction: "up" or "down" (default "down").
        clicks: Number of scroll clicks (default 3).
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    if direction == 'up':
        session.vnc_client.mouse.scroll_up(repeat=clicks)
    else:
        session.vnc_client.mouse.scroll_down(repeat=clicks)

    return f'Scrolled {direction} {clicks} clicks.'


@mcp.tool()
async def vnc_drag(
    ctx: Context,
    session_id: str,
    start_x: int,
    start_y: int,
    end_x: int,
    end_y: int,
) -> str:
    """Drag from one point to another on the VM display (click and hold, move, release).

    Args:
        session_id: The session ID returned by vm_connect.
        start_x: Starting X coordinate.
        start_y: Starting Y coordinate.
        end_x: Ending X coordinate.
        end_y: Ending Y coordinate.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    mouse = session.vnc_client.mouse
    mouse.move(start_x, start_y)
    await asyncio.sleep(0.05)
    with mouse.hold():
        await asyncio.sleep(0.1)
        mouse.move(end_x, end_y)
        await asyncio.sleep(0.1)
    return f'Dragged from ({start_x}, {start_y}) to ({end_x}, {end_y}).'


@mcp.tool()
async def vnc_execute_sequence(ctx: Context, session_id: str, actions: list[dict[str, Any]]) -> list[str]:
    """Execute a batch of input actions in sequence. Each action is a dict with
    a "type" field and relevant parameters. Supports waits between actions.

    Action types:
        - {"type": "click", "x": N, "y": N, "button": "left"}
        - {"type": "double_click", "x": N, "y": N}
        - {"type": "move", "x": N, "y": N}
        - {"type": "type", "text": "..."}
        - {"type": "key", "key": "Enter"}
        - {"type": "combo", "keys": ["Ctrl", "c"]}
        - {"type": "scroll", "direction": "down", "clicks": 3}
        - {"type": "wait", "seconds": 0.5}

    Args:
        session_id: The session ID returned by vm_connect.
        actions: List of action dicts to execute in order.

    Returns:
        List of result strings, one per action.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    vnc = session.vnc_client
    results: list[str] = []

    for action in actions:
        action_type = action.get('type', '')

        if action_type == 'wait':
            seconds = float(action.get('seconds', 0.5))
            await asyncio.sleep(seconds)
            results.append(f'Waited {seconds}s.')

        elif action_type == 'click':
            x, y = action['x'], action['y']
            vnc.mouse.move(x, y)
            await asyncio.sleep(0.05)
            button = action.get('button', 'left')
            if button == 'right':
                vnc.mouse.right_click()
            else:
                vnc.mouse.click()
            results.append(f'Clicked {button} at ({x}, {y}).')

        elif action_type == 'double_click':
            x, y = action['x'], action['y']
            vnc.mouse.move(x, y)
            await asyncio.sleep(0.05)
            vnc.mouse.click()
            await asyncio.sleep(0.08)
            vnc.mouse.click()
            results.append(f'Double-clicked at ({x}, {y}).')

        elif action_type == 'move':
            x, y = action['x'], action['y']
            vnc.mouse.move(x, y)
            results.append(f'Moved to ({x}, {y}).')

        elif action_type == 'type':
            text = action['text']
            vnc.keyboard.write(text)
            results.append(f'Typed {len(text)} characters.')

        elif action_type == 'key':
            key = action['key']
            vnc.keyboard.press(key)
            results.append(f'Pressed {key}.')

        elif action_type == 'combo':
            keys = action['keys']
            vnc.keyboard.press(*keys)
            results.append(f'Pressed {"+".join(keys)}.')

        elif action_type == 'scroll':
            direction = action.get('direction', 'down')
            clicks = action.get('clicks', 3)
            if direction == 'up':
                vnc.mouse.scroll_up(repeat=clicks)
            else:
                vnc.mouse.scroll_down(repeat=clicks)
            results.append(f'Scrolled {direction} {clicks} clicks.')

        else:
            results.append(f'Unknown action type: {action_type}')

    return results


# ---------------------------------------------------------------------------
# QMP-based mouse input (works without VNC, uses input-send-event)
# ---------------------------------------------------------------------------


@mcp.tool()
async def qmp_mouse_move(
    ctx: Context,
    session_id: str,
    x: int,
    y: int,
    absolute: bool = True,
) -> str:
    """Move the mouse cursor via QMP input-send-event. Works without VNC.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate (absolute pixel position, or relative delta).
        y: Y coordinate (absolute pixel position, or relative delta).
        absolute: If True, use absolute coordinates (requires USB tablet).
            If False, use relative motion.

    Returns:
        Status message.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    await qmp_send_mouse_move(session.qmp_client, x, y, absolute=absolute)
    mode = 'absolute' if absolute else 'relative'
    return f'Mouse moved to ({x}, {y}) [{mode}] via QMP.'


@mcp.tool()
async def qmp_mouse_click(
    ctx: Context,
    session_id: str,
    x: int,
    y: int,
    button: str = 'left',
) -> str:
    """Click at coordinates via QMP input-send-event. Works without VNC.

    Sends move + button-press + button-release. Requires a USB tablet device
    in the VM for absolute positioning.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate to click.
        y: Y coordinate to click.
        button: Mouse button -- 'left', 'right', or 'middle'.

    Returns:
        Status message.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    await qmp_send_click(session.qmp_client, x, y, button)
    return f'Clicked {button} at ({x}, {y}) via QMP input-send-event.'


@mcp.tool()
async def qmp_mouse_double_click(
    ctx: Context,
    session_id: str,
    x: int,
    y: int,
) -> str:
    """Double-click at coordinates via QMP input-send-event.

    Args:
        session_id: The session ID returned by vm_connect.
        x: X coordinate.
        y: Y coordinate.

    Returns:
        Status message.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    await qmp_send_click(session.qmp_client, x, y, 'left', pause=0.02)
    await asyncio.sleep(0.08)
    await qmp_send_click(session.qmp_client, x, y, 'left', pause=0.02)
    return f'Double-clicked at ({x}, {y}) via QMP input-send-event.'
