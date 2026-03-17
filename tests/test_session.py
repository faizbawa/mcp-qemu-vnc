import pytest

from mcp_qemu_vnc.core.session import Session, SessionStore, _parse_address


def test_session_defaults():
    session = Session()
    assert session.session_id
    assert len(session.session_id) == 8
    assert not session.has_qmp
    assert not session.has_vnc
    assert not session.has_serial


def test_session_summary():
    session = Session(vnc_host='localhost', vnc_port=5910, qmp_socket='/tmp/qmp.sock')
    summary = session.summary()
    assert summary['session_id'] == session.session_id
    assert summary['vnc'] == 'not connected'
    assert summary['qmp'] == 'not connected'


@pytest.mark.asyncio
async def test_session_store_add_get():
    store = SessionStore()
    session = Session()
    await store.add(session)
    assert store.get(session.session_id) is session
    assert len(store) == 1


@pytest.mark.asyncio
async def test_session_store_remove():
    store = SessionStore()
    session = Session()
    await store.add(session)
    removed = await store.remove(session.session_id)
    assert removed is session
    assert len(store) == 0


@pytest.mark.asyncio
async def test_session_store_list():
    store = SessionStore()
    s1 = Session(vnc_host='host1')
    s2 = Session(vnc_host='host2')
    await store.add(s1)
    await store.add(s2)
    items = store.list_all()
    assert len(items) == 2


def test_session_store_get_missing():
    store = SessionStore()
    try:
        store.get('nonexistent')
        assert False, 'Should have raised ValueError'  # noqa: B011
    except ValueError as e:
        assert 'nonexistent' in str(e)


def test_parse_address_unix_socket():
    assert _parse_address('/tmp/qmp.sock') == '/tmp/qmp.sock'
    assert _parse_address('/var/run/monitor.sock') == '/var/run/monitor.sock'


def test_parse_address_tcp():
    assert _parse_address('10.0.0.1:4444') == ('10.0.0.1', 4444)
    assert _parse_address('localhost:5555') == ('localhost', 5555)


def test_parse_address_empty():
    assert _parse_address('') == ''


def test_parse_address_unix_with_colon():
    result = _parse_address('/tmp/some:path/qmp.sock')
    assert result == '/tmp/some:path/qmp.sock'


def test_session_qmp_address_unix():
    s = Session(qmp_socket='/tmp/qmp.sock')
    assert s.qmp_address == '/tmp/qmp.sock'


def test_session_qmp_address_tcp():
    s = Session(qmp_socket='10.0.0.1:4444')
    assert s.qmp_address == ('10.0.0.1', 4444)


def test_session_serial_address_tcp():
    s = Session(serial_socket='host1:9000')
    assert s.serial_address == ('host1', 9000)


def test_session_has_qga_default():
    s = Session()
    assert not s.has_qga


def test_session_qga_address_unix():
    s = Session(qga_socket='/tmp/qga.sock')
    assert s.qga_address == '/tmp/qga.sock'


def test_session_qga_address_tcp():
    s = Session(qga_socket='10.0.0.1:4445')
    assert s.qga_address == ('10.0.0.1', 4445)


def test_session_qga_address_empty():
    s = Session(qga_socket='')
    assert s.qga_address == ''


def test_session_summary_includes_qga():
    s = Session(vnc_host='localhost', qga_socket='/tmp/qga.sock')
    summary = s.summary()
    assert 'qga' in summary
    assert summary['qga'] == 'not connected'


class _FakeQGA:
    pass


def test_session_has_qga_with_client():
    s = Session()
    s.qga_client = _FakeQGA()
    assert s.has_qga


def test_session_summary_qga_connected():
    s = Session(qga_socket='/tmp/qga.sock')
    s.qga_client = _FakeQGA()
    summary = s.summary()
    assert summary['qga'] == '/tmp/qga.sock'
