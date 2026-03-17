"""OS-aware convenience tools built on the Guest Agent layer.

Windows tools: Event Viewer, Registry, Services.
Linux tools: dmesg, journalctl, systemd services.
Cross-OS: crash detection combining QGA + QMP/VNC.
"""

from __future__ import annotations

from typing import Any

from fastmcp import Context

from mcp_qemu_vnc.core.qmp_client import qmp_execute
from mcp_qemu_vnc.server import mcp
from mcp_qemu_vnc.server.helpers import get_session, require_qga

# ---------------------------------------------------------------------------
# Windows
# ---------------------------------------------------------------------------


@mcp.tool()
async def win_eventlog(
    ctx: Context,
    session_id: str,
    log_name: str = 'System',
    max_events: int = 20,
    level: str | None = None,
    event_id: int | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Query Windows Event Viewer logs from the guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        log_name: Event log name -- 'System', 'Application', 'Security', 'Setup', etc.
        max_events: Maximum number of events to return.
        level: Filter by level -- 'Critical' (1), 'Error' (2), 'Warning' (3), 'Information' (4).
        event_id: Filter by a specific Event ID number (e.g. 15 for vTPM).
        provider: Filter by provider/source name.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr' from the PowerShell query.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    level_map = {'Critical': 1, 'Error': 2, 'Warning': 3, 'Information': 4}

    filters: dict[str, Any] = {'LogName': log_name}
    if level and level in level_map:
        filters['Level'] = level_map[level]
    if event_id is not None:
        filters['Id'] = event_id
    if provider:
        filters['ProviderName'] = provider

    if len(filters) > 1:
        hashtable = '; '.join(f"{k}='{v}'" if isinstance(v, str) else f'{k}={v}' for k, v in filters.items())
        ps_cmd = f"Get-WinEvent -FilterHashtable @{{{hashtable}}} -MaxEvents {max_events}"
    else:
        ps_cmd = f"Get-WinEvent -LogName '{log_name}' -MaxEvents {max_events}"

    ps_cmd += ' | Format-List TimeCreated, Id, LevelDisplayName, ProviderName, Message'

    result = await session.qga_client.exec_shell(ps_cmd, guest_os='windows')
    result['log_name'] = log_name
    return result


@mcp.tool()
async def win_registry(
    ctx: Context,
    session_id: str,
    action: str,
    key_path: str,
    value_name: str | None = None,
    value_data: str | None = None,
    value_type: str = 'REG_SZ',
) -> dict[str, Any]:
    """Get or set a Windows registry value inside the guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        action: 'get' to query or 'set' to write a registry value.
        key_path: Registry key path (e.g. 'HKLM\\\\SOFTWARE\\\\Microsoft\\\\...').
        value_name: Registry value name (required for 'set', optional for 'get').
        value_data: Data to write (required for 'set').
        value_type: Registry type: REG_SZ, REG_DWORD, REG_QWORD, REG_BINARY, etc.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    if action == 'get':
        cmd = f'reg query "{key_path}"'
        if value_name:
            cmd += f' /v "{value_name}"'
    elif action == 'set':
        if not value_name or value_data is None:
            msg = "'set' requires both value_name and value_data"
            raise ValueError(msg)
        cmd = f'reg add "{key_path}" /v "{value_name}" /t {value_type} /d "{value_data}" /f'
    else:
        msg = f"Unknown action '{action}'. Use 'get' or 'set'."
        raise ValueError(msg)

    return await session.qga_client.exec_command('cmd.exe', args=['/c', cmd])


@mcp.tool()
async def win_service(
    ctx: Context,
    session_id: str,
    service_name: str,
    action: str = 'status',
) -> dict[str, Any]:
    """Check or control a Windows service inside the guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        service_name: Windows service name (e.g. 'wuauserv', 'QEMU-GA', 'sshd').
        action: 'status', 'start', 'stop', or 'restart'.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    if action == 'status':
        cmd = f"Get-Service -Name '{service_name}' | Format-List Name, Status, StartType, DisplayName"
    elif action in ('start', 'stop', 'restart'):
        verb = {'start': 'Start', 'stop': 'Stop', 'restart': 'Restart'}[action]
        cmd = (
            f"{verb}-Service -Name '{service_name}' -Force; "
            f"Get-Service -Name '{service_name}' | Format-List Name, Status"
        )
    else:
        msg = f"Unknown action '{action}'. Use 'status', 'start', 'stop', or 'restart'."
        raise ValueError(msg)

    return await session.qga_client.exec_shell(cmd, guest_os='windows')


@mcp.tool()
async def win_tpm_status(ctx: Context, session_id: str) -> dict[str, Any]:
    """Query TPM status and details from a Windows guest.

    Combines ``Get-Tpm`` and ``Get-WmiObject Win32_Tpm`` to retrieve
    version, manufacturer, readiness, and Event ID 15 occurrences.

    Args:
        session_id: The session ID returned by vm_connect.

    Returns:
        Dict with 'tpm_info' and 'event_id_15' results.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    qga = session.qga_client
    tpm_result = await qga.exec_shell('Get-Tpm | Format-List *', guest_os='windows', timeout=30)
    evt_result = await qga.exec_shell(
        "Get-WinEvent -FilterHashtable @{LogName='System'; Id=15} -MaxEvents 10 -ErrorAction SilentlyContinue "
        '| Format-List TimeCreated, Id, LevelDisplayName, ProviderName, Message',
        guest_os='windows',
        timeout=30,
    )
    return {
        'tpm_info': tpm_result,
        'event_id_15': evt_result,
    }


# ---------------------------------------------------------------------------
# Linux
# ---------------------------------------------------------------------------


@mcp.tool()
async def linux_dmesg(
    ctx: Context,
    session_id: str,
    lines: int = 50,
    level: str | None = None,
    facility: str | None = None,
    grep: str | None = None,
) -> dict[str, Any]:
    """Get kernel ring buffer messages (dmesg) from a Linux guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        lines: Number of recent lines to return.
        level: Filter by level -- 'emerg', 'alert', 'crit', 'err', 'warn', 'notice', 'info', 'debug'.
        facility: Filter by facility -- 'kern', 'user', 'daemon', etc.
        grep: Grep pattern to filter messages.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    cmd = 'dmesg --time-format iso'
    if level:
        cmd += f' --level={level}'
    if facility:
        cmd += f' --facility={facility}'
    cmd += f' | tail -n {lines}'
    if grep:
        cmd = f'{cmd} | grep -i "{grep}"'

    return await session.qga_client.exec_shell(cmd, guest_os='linux')


@mcp.tool()
async def linux_journal(
    ctx: Context,
    session_id: str,
    unit: str | None = None,
    lines: int = 50,
    priority: str | None = None,
    since: str | None = None,
    grep: str | None = None,
) -> dict[str, Any]:
    """Query systemd journal logs from a Linux guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        unit: Filter by systemd unit (e.g. 'sshd', 'NetworkManager').
        lines: Number of recent lines.
        priority: Filter by priority -- 'emerg', 'alert', 'crit', 'err', 'warning', 'notice', 'info', 'debug'.
        since: Time filter (e.g. '1 hour ago', 'today', '2025-01-15').
        grep: Grep pattern to filter log messages.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    cmd = 'journalctl --no-pager'
    if unit:
        cmd += f' -u {unit}'
    if priority:
        cmd += f' -p {priority}'
    if since:
        cmd += f" --since='{since}'"
    if grep:
        cmd += f" --grep='{grep}'"
    cmd += f' -n {lines}'

    return await session.qga_client.exec_shell(cmd, guest_os='linux')


@mcp.tool()
async def linux_service(
    ctx: Context,
    session_id: str,
    service_name: str,
    action: str = 'status',
) -> dict[str, Any]:
    """Check or control a systemd service in a Linux guest VM.

    Args:
        session_id: The session ID returned by vm_connect.
        service_name: Service name (e.g. 'sshd', 'httpd', 'NetworkManager').
        action: 'status', 'start', 'stop', 'restart', or 'enable'.

    Returns:
        Dict with 'exitcode', 'stdout', 'stderr'.
    """
    session = get_session(ctx, session_id)
    require_qga(session)

    cmd = f'systemctl {action} {service_name}'
    if action == 'status':
        cmd += ' --no-pager -l'

    return await session.qga_client.exec_shell(cmd, guest_os='linux')


# ---------------------------------------------------------------------------
# Cross-OS
# ---------------------------------------------------------------------------


@mcp.tool()
async def crash_check(
    ctx: Context,
    session_id: str,
    guest_os: str = 'auto',
) -> dict[str, Any]:
    """Check if the VM has crashed (BSOD, kernel panic, or guest agent unresponsive).

    Pings the guest agent. If unresponsive, checks the VM's QMP status.
    If responsive, queries for critical events (Windows) or kernel messages (Linux).

    Args:
        session_id: The session ID returned by vm_connect.
        guest_os: 'linux', 'windows', or 'auto' (tries both).

    Returns:
        Dict with 'healthy' boolean and diagnostic details.
    """
    session = get_session(ctx, session_id)

    result: dict[str, Any] = {'session_id': session_id, 'guest_os': guest_os}

    if session.has_qmp:
        try:
            vm_state = await qmp_execute(session.qmp_client, 'query-status')
            result['vm_status'] = vm_state
        except Exception as e:  # noqa: BLE001
            result['vm_status'] = {'error': str(e)}

    if not session.has_qga:
        result['healthy'] = None
        result['note'] = 'No QGA connection -- cannot check guest health. VM status above may help.'
        return result

    alive = await session.qga_client.ping()
    result['qga_responsive'] = alive

    if not alive:
        result['healthy'] = False
        result['diagnosis'] = (
            'VM is running but guest agent is unresponsive. '
            'Possible BSOD, kernel panic, or agent not installed.'
        )
        return result

    result['healthy'] = True
    diagnostics: list[str] = []

    if guest_os in ('windows', 'auto'):
        try:
            evt = await session.qga_client.exec_shell(
                "Get-WinEvent -FilterHashtable @{LogName='System'; Level=1} -MaxEvents 5 "
                '-ErrorAction SilentlyContinue | Format-List TimeCreated, Id, Message',
                guest_os='windows', timeout=15,
            )
            if evt['exitcode'] == 0 and evt['stdout'].strip():
                result['windows_critical_events'] = evt['stdout']
                diagnostics.append('Windows critical events found')
        except Exception as e:  # noqa: BLE001
            diagnostics.append(f'Windows event check skipped: {e}')

    if guest_os in ('linux', 'auto'):
        try:
            dmesg = await session.qga_client.exec_shell(
                'dmesg --level=emerg,alert,crit | tail -20',
                guest_os='linux', timeout=10,
            )
            if dmesg['exitcode'] == 0 and dmesg['stdout'].strip():
                result['linux_critical_dmesg'] = dmesg['stdout']
                diagnostics.append('Linux critical kernel messages found')
        except Exception as e:  # noqa: BLE001
            diagnostics.append(f'Linux dmesg check skipped: {e}')

    if diagnostics:
        result['warnings'] = diagnostics
    return result
