from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_hmp
from mcp_qemu_vnc.core.vnc_client import capture_region, capture_screenshot, find_text, wait_for_screen_change
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp, require_vnc


@mcp.tool()
async def vnc_screenshot(
    ctx: Context,
    session_id: str,
    max_width: int = 0,
    ocr: bool = False,
    save_path: str = '',
) -> dict[str, Any]:
    """Capture a full-desktop screenshot from the VM's VNC display.

    Args:
        session_id: The session ID returned by vm_connect.
        max_width: Maximum width to downscale to (0 = no limit). Useful to save tokens.
        ocr: If True, run OCR on the screenshot and include the extracted text.
            Requires pytesseract + tesseract-ocr on the host.
        save_path: If set, save the PNG screenshot to this local file path.
            Parent directories are created automatically.

    Returns:
        Dict with base64-encoded PNG image, width, height, and optionally 'text'.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    png_bytes, width, height, text = await capture_screenshot(
        session.vnc_client, max_width=max_width, ocr=ocr,
    )

    if save_path:
        dest = Path(save_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(png_bytes)

    result: dict[str, Any] = {
        'image': base64.b64encode(png_bytes).decode('ascii'),
        'width': width,
        'height': height,
        'format': 'png',
        'encoding': 'base64',
    }
    if save_path:
        result['saved_to'] = str(Path(save_path).resolve())
    if ocr:
        result['text'] = text
    return result


@mcp.tool()
async def vnc_screenshot_region(
    ctx: Context,
    session_id: str,
    x: int,
    y: int,
    width: int,
    height: int,
) -> dict[str, Any]:
    """Capture a rectangular region of the VM's VNC display.
    Use this to focus on a specific dialog, error message, or status bar.

    Args:
        session_id: The session ID returned by vm_connect.
        x: Left edge of the region.
        y: Top edge of the region.
        width: Width of the region.
        height: Height of the region.

    Returns:
        Dict with base64-encoded PNG image of the region.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    png_bytes, w, h = await capture_region(session.vnc_client, x, y, width, height)
    return {
        'image': base64.b64encode(png_bytes).decode('ascii'),
        'width': w,
        'height': h,
        'region': {'x': x, 'y': y, 'width': width, 'height': height},
        'format': 'png',
        'encoding': 'base64',
    }


@mcp.tool()
async def vnc_screen_info(ctx: Context, session_id: str) -> dict[str, Any]:
    """Get the VNC display resolution without capturing a screenshot.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Dict with width and height of the display.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    video = session.vnc_client.video
    if video is None:
        return {'width': 0, 'height': 0, 'note': 'No framebuffer available'}
    return {'width': video.width, 'height': video.height}


@mcp.tool()
async def vnc_wait_for_change(
    ctx: Context,
    session_id: str,
    timeout: float = 30.0,
    poll_interval: float = 1.0,
    region_x: int = 0,
    region_y: int = 0,
    region_width: int = 0,
    region_height: int = 0,
) -> dict[str, Any]:
    """Wait until the VNC screen changes. Useful after interactions to confirm
    the UI updated, or to wait for boot/install/reboot to finish.

    Args:
        session_id: The session ID returned by vm_connect.
        timeout: Maximum seconds to wait (default 30).
        poll_interval: How often to check for changes in seconds (default 1).
        region_x: Optional region left edge (0 = watch full screen).
        region_y: Optional region top edge.
        region_width: Optional region width.
        region_height: Optional region height.

    Returns:
        Dict indicating whether the screen changed within the timeout.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    region = None
    if region_width > 0 and region_height > 0:
        region = (region_x, region_y, region_width, region_height)

    changed = await wait_for_screen_change(
        session.vnc_client,
        timeout=timeout,
        poll_interval=poll_interval,
        region=region,
    )
    return {'changed': changed, 'timeout_seconds': timeout}


@mcp.tool()
async def vnc_find_text(ctx: Context, session_id: str, query: str) -> dict[str, Any]:
    """Find text on the VM's VNC screen and return its bounding-box coordinates.
    Use this to locate buttons, labels, or any visible text before clicking.

    The search is case-insensitive and matches both individual words and
    multi-word phrases across the same line.

    Args:
        session_id: The session ID returned by vm_connect.
        query: The text to search for (case-insensitive substring match).

    Returns:
        Dict with 'matches' -- a list of found elements, each containing:
        text, x, y, width, height, center_x, center_y, confidence.
        Use center_x/center_y with vnc_click to click the element.
    """
    session = get_session(ctx, session_id)
    require_vnc(session)

    matches = await find_text(session.vnc_client, query)
    return {'query': query, 'matches': matches, 'count': len(matches)}


@mcp.tool()
async def qmp_screendump(
    ctx: Context,
    session_id: str,
    remote_path: str = '/tmp/mcp_screendump.ppm',  # noqa: S108
) -> dict[str, Any]:
    """Capture a VM screenshot via QMP ``screendump`` command. This saves the
    framebuffer as a PPM file on the QEMU host (not the guest). Useful when
    VNC is unavailable or flaky.

    The screendump is stored on the host running QEMU. Retrieve the file via
    SSH/SCP or use guest_exec to analyze it.

    Args:
        session_id: The session ID returned by vm_connect.
        remote_path: File path on the QEMU host to save the PPM image.

    Returns:
        Dict with 'path' and confirmation.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    output = await qmp_hmp(session.qmp_client, f'screendump {remote_path}')
    return {
        'path': remote_path,
        'format': 'ppm',
        'note': 'Saved on QEMU host filesystem. Retrieve via SSH/SCP.',
        'qmp_output': output,
    }
