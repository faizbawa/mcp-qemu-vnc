from fastmcp import FastMCP

from mcp_qemu_vnc.core import lifespan

__all__ = ['mcp']

mcp = FastMCP('mcp-qemu-vnc', lifespan=lifespan)

from mcp_qemu_vnc.server import (  # noqa: E402, F401
    clipboard,
    guest,
    hotplug,
    input,
    os_tools,
    qmp,
    screen,
    serial,
    snapshot,
    vm,
)
