"""Tests for disconnect_session -- graceful teardown of all session channels."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from mcp_qemu_vnc.core.session import Session, disconnect_session


@pytest.mark.asyncio
async def test_disconnect_vnc_only(vnc_session: Session):
    with patch('mcp_qemu_vnc.core.session.disconnect_vnc', new_callable=AsyncMock) as mock_vnc:
        errors = await disconnect_session(vnc_session)

    assert errors == []
    mock_vnc.assert_awaited_once_with(vnc_session.vnc_client)


@pytest.mark.asyncio
async def test_disconnect_qmp_only(qmp_session: Session):
    with patch('mcp_qemu_vnc.core.session.disconnect_qmp', new_callable=AsyncMock) as mock_qmp:
        errors = await disconnect_session(qmp_session)

    assert errors == []
    mock_qmp.assert_awaited_once_with(qmp_session.qmp_client)


@pytest.mark.asyncio
async def test_disconnect_all_channels(full_session: Session):
    with (
        patch('mcp_qemu_vnc.core.session.disconnect_vnc', new_callable=AsyncMock) as mock_vnc,
        patch('mcp_qemu_vnc.core.session.disconnect_qmp', new_callable=AsyncMock) as mock_qmp,
        patch('mcp_qemu_vnc.core.session.disconnect_serial', new_callable=AsyncMock) as mock_serial,
        patch('mcp_qemu_vnc.core.session.disconnect_qga', new_callable=AsyncMock) as mock_qga,
    ):
        errors = await disconnect_session(full_session)

    assert errors == []
    mock_vnc.assert_awaited_once()
    mock_qmp.assert_awaited_once()
    mock_serial.assert_awaited_once()
    mock_qga.assert_awaited_once()


@pytest.mark.asyncio
async def test_disconnect_collects_errors(vnc_session: Session):
    with patch(
        'mcp_qemu_vnc.core.session.disconnect_vnc',
        new_callable=AsyncMock,
        side_effect=OSError('connection reset'),
    ):
        errors = await disconnect_session(vnc_session)

    assert len(errors) == 1
    assert 'VNC' in errors[0]
    assert 'connection reset' in errors[0]


@pytest.mark.asyncio
async def test_disconnect_bare_session_is_noop(session: Session):
    errors = await disconnect_session(session)
    assert errors == []


@pytest.mark.asyncio
async def test_disconnect_partial_errors(full_session: Session):
    """VNC and QGA fail, but QMP and Serial succeed -- both errors collected."""
    with (
        patch(
            'mcp_qemu_vnc.core.session.disconnect_vnc',
            new_callable=AsyncMock,
            side_effect=RuntimeError('vnc boom'),
        ),
        patch('mcp_qemu_vnc.core.session.disconnect_qmp', new_callable=AsyncMock),
        patch('mcp_qemu_vnc.core.session.disconnect_serial', new_callable=AsyncMock),
        patch(
            'mcp_qemu_vnc.core.session.disconnect_qga',
            new_callable=AsyncMock,
            side_effect=RuntimeError('qga boom'),
        ),
    ):
        errors = await disconnect_session(full_session)

    assert len(errors) == 2
    assert any('VNC' in e for e in errors)
    assert any('QGA' in e for e in errors)
