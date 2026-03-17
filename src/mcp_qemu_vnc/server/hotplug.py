from __future__ import annotations

from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_execute
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qmp


@mcp.tool()
async def vm_device_add(
    ctx: Context,
    session_id: str,
    driver: str,
    device_id: str = '',
    bus: str = '',
    extra_args: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Hotplug a device into the VM via QMP device_add. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        driver: Device driver name (e.g. "virtio-blk-pci", "virtio-net-pci", "usb-storage").
        device_id: Unique ID for the device (auto-generated if empty).
        bus: PCIe bus to attach to (e.g. "pcie_extra_root_port_0").
        extra_args: Additional device arguments as key-value pairs.

    Returns:
        QMP response confirming the device was added.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    args: dict[str, Any] = {'driver': driver}
    if device_id:
        args['id'] = device_id
    if bus:
        args['bus'] = bus
    if extra_args:
        args.update(extra_args)

    result = await qmp_execute(session.qmp_client, 'device_add', args)
    return {'status': 'added', 'driver': driver, 'id': device_id, 'result': result}


@mcp.tool()
async def vm_device_del(ctx: Context, session_id: str, device_id: str) -> dict[str, Any]:
    """Hot-unplug a device from the VM via QMP device_del. Requires QMP connection.

    Args:
        session_id: The session ID returned by vm_connect.
        device_id: The ID of the device to remove (as used in device_add).

    Returns:
        QMP response confirming the device was removed.
    """
    session = get_session(ctx, session_id)
    require_qmp(session)

    result = await qmp_execute(session.qmp_client, 'device_del', {'id': device_id})
    return {'status': 'removed', 'id': device_id, 'result': result}
