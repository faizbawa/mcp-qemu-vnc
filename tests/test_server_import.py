def test_server_imports():
    from mcp_qemu_vnc.server import mcp

    assert mcp.name == 'mcp-qemu-vnc'


def test_core_imports():
    from mcp_qemu_vnc.core import LifespanContext, Session, SessionStore

    assert LifespanContext is not None
    assert Session is not None
    assert SessionStore is not None
