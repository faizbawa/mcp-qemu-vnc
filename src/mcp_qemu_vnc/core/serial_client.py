from __future__ import annotations

import asyncio

from loguru import logger


async def connect_serial(address: str | tuple[str, int]) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    """Connect to a QEMU serial console.

    Args:
        address: Unix socket path (str) or TCP address as (host, port) tuple.
    """
    if isinstance(address, tuple):
        host, port = address
        logger.info(f'Connecting to serial console via TCP: {host}:{port}')
        reader, writer = await asyncio.open_connection(host, port)
    else:
        logger.info(f'Connecting to serial socket: {address}')
        reader, writer = await asyncio.open_unix_connection(address)
    logger.info('Serial console connected')
    return reader, writer


async def disconnect_serial(writer: asyncio.StreamWriter) -> None:
    """Close the serial console connection."""
    try:
        writer.close()
        await writer.wait_closed()
        logger.info('Serial console disconnected')
    except Exception as e:  # noqa: BLE001
        logger.warning(f'Serial disconnect error: {e}')


async def read_serial(reader: asyncio.StreamReader, max_bytes: int = 8192, timeout: float = 2.0) -> str:
    """Read available data from the serial console."""
    try:
        data = await asyncio.wait_for(reader.read(max_bytes), timeout=timeout)
        return data.decode('utf-8', errors='replace')
    except asyncio.TimeoutError:
        return ''


async def write_serial(writer: asyncio.StreamWriter, data: str) -> None:
    """Write data to the serial console."""
    writer.write(data.encode('utf-8'))
    await writer.drain()
