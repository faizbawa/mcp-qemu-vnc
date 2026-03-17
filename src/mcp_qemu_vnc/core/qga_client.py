"""Async QEMU Guest Agent (QGA) client.

QGA uses a JSON-RPC protocol over virtio-serial (Unix socket or TCP).
Unlike QMP, there is no initial greeting or capability negotiation.
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

from loguru import logger

EXEC_POLL_INTERVAL = 1.0
EXEC_POLL_TIMEOUT = 60.0


class QGAClient:
    """Async client for the QEMU Guest Agent protocol."""

    def __init__(self) -> None:
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self, address: str | tuple[str, int]) -> None:
        if isinstance(address, tuple):
            host, port = address
            logger.info(f'QGA connecting via TCP: {host}:{port}')
            self._reader, self._writer = await asyncio.open_connection(host, port)
        else:
            logger.info(f'QGA connecting via Unix socket: {address}')
            self._reader, self._writer = await asyncio.open_unix_connection(address)
        logger.info('QGA connection established')

    async def disconnect(self) -> None:
        if self._writer and not self._writer.is_closing():
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except Exception as e:  # noqa: BLE001
                logger.debug(f'QGA writer close error (ignored): {e}')
        self._reader = None
        self._writer = None
        logger.info('QGA disconnected')

    async def execute(self, command: str, arguments: dict[str, Any] | None = None) -> Any:
        """Send a QGA command and return the result."""
        if not self.connected:
            msg = 'QGA client is not connected'
            raise RuntimeError(msg)

        payload: dict[str, Any] = {'execute': command}
        if arguments:
            payload['arguments'] = arguments

        async with self._lock:
            data = json.dumps(payload) + '\n'
            logger.debug(f'QGA send: {command} {arguments or {}}')
            self._writer.write(data.encode())  # type: ignore[union-attr]
            await self._writer.drain()  # type: ignore[union-attr]

            response_line = await asyncio.wait_for(
                self._reader.readline(),  # type: ignore[union-attr]
                timeout=10.0,
            )

        if not response_line:
            msg = f'QGA command {command!r} returned empty response'
            raise RuntimeError(msg)

        response = json.loads(response_line.decode().strip())
        if 'error' in response:
            msg = f"QGA error: {response['error']}"
            raise RuntimeError(msg)

        return response.get('return', response)

    async def ping(self) -> bool:
        try:
            await self.execute('guest-ping')
            return True
        except Exception:  # noqa: BLE001
            return False

    async def get_info(self) -> dict[str, Any]:
        return await self.execute('guest-info')

    async def exec_command(
        self,
        path: str,
        args: list[str] | None = None,
        env: list[str] | None = None,
        input_data: str | None = None,
        capture_output: bool = True,
        timeout: float = EXEC_POLL_TIMEOUT,
    ) -> dict[str, Any]:
        """Execute a command inside the guest VM."""
        arguments: dict[str, Any] = {
            'path': path,
            'capture-output': capture_output,
        }
        if args:
            arguments['arg'] = args
        if env:
            arguments['env'] = env
        if input_data:
            arguments['input-data'] = base64.b64encode(input_data.encode()).decode()

        result = await self.execute('guest-exec', arguments)
        pid = result.get('pid')
        if pid is None:
            msg = f'guest-exec did not return a PID: {result}'
            raise RuntimeError(msg)

        elapsed = 0.0
        while elapsed < timeout:
            await asyncio.sleep(EXEC_POLL_INTERVAL)
            elapsed += EXEC_POLL_INTERVAL
            status = await self.execute('guest-exec-status', {'pid': pid})
            if status.get('exited', False):
                return _decode_exec_result(status)

        msg = f'guest-exec PID {pid} did not complete within {timeout}s'
        raise TimeoutError(msg)

    async def exec_shell(
        self, command: str, guest_os: str = 'linux', timeout: float = EXEC_POLL_TIMEOUT,
    ) -> dict[str, Any]:
        """Execute a shell command with the appropriate interpreter."""
        if guest_os == 'windows':
            return await self.exec_command(
                'powershell.exe', args=['-NoProfile', '-Command', command], timeout=timeout,
            )
        return await self.exec_command('/bin/bash', args=['-c', command], timeout=timeout)

    async def file_read(self, guest_path: str) -> str:
        """Read an entire file from the guest."""
        handle = await self.execute('guest-file-open', {'path': guest_path, 'mode': 'r'})
        try:
            chunks: list[str] = []
            while True:
                result = await self.execute('guest-file-read', {'handle': handle, 'count': 65536})
                if 'buf-b64' in result:
                    chunk = base64.b64decode(result['buf-b64']).decode('utf-8', errors='replace')
                    if not chunk:
                        break
                    chunks.append(chunk)
                else:
                    break
                if result.get('eof', False):
                    break
            return ''.join(chunks)
        finally:
            await self.execute('guest-file-close', {'handle': handle})

    async def file_write(self, guest_path: str, content: str) -> int:
        """Write content to a file in the guest."""
        handle = await self.execute('guest-file-open', {'path': guest_path, 'mode': 'w'})
        try:
            encoded = base64.b64encode(content.encode()).decode()
            result = await self.execute('guest-file-write', {'handle': handle, 'buf-b64': encoded})
            return result.get('count', 0)
        finally:
            await self.execute('guest-file-close', {'handle': handle})

    async def get_network_interfaces(self) -> list[dict[str, Any]]:
        return await self.execute('guest-network-get-interfaces')


def _decode_exec_result(status: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {
        'exitcode': status.get('exitcode', -1),
        'stdout': '',
        'stderr': '',
    }
    if 'out-data' in status:
        result['stdout'] = base64.b64decode(status['out-data']).decode('utf-8', errors='replace')
    if 'err-data' in status:
        result['stderr'] = base64.b64decode(status['err-data']).decode('utf-8', errors='replace')
    if status.get('out-truncated'):
        result['stdout_truncated'] = True
    if status.get('err-truncated'):
        result['stderr_truncated'] = True
    return result


async def connect_qga(address: str | tuple[str, int]) -> QGAClient:
    """Connect to a QEMU Guest Agent endpoint."""
    client = QGAClient()
    await client.connect(address)
    return client


async def disconnect_qga(client: QGAClient) -> None:
    """Disconnect from the Guest Agent."""
    try:
        await client.disconnect()
    except Exception as e:  # noqa: BLE001
        logger.warning(f'QGA disconnect error: {e}')
