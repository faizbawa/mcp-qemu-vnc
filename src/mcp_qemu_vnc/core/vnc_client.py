from __future__ import annotations

import asyncio
import io
from typing import Any

import asyncvnc2
import numpy as np
from loguru import logger
from PIL import Image


class VNCConnection:
    """Wrapper that manages the asyncvnc2 async-context-manager lifecycle."""

    def __init__(self) -> None:
        self._client: Any = None
        self._cm: Any = None

    async def connect(self, host: str, port: int = 5900, password: str | None = None) -> None:
        logger.info(f'Connecting to VNC: {host}:{port}')
        self._cm = asyncvnc2.connect(host, port, password=password)
        self._client = await self._cm.__aenter__()
        logger.info(f'VNC connected: {host}:{port}')

    async def disconnect(self) -> None:
        try:
            if self._cm:
                await self._cm.__aexit__(None, None, None)
            logger.info('VNC disconnected')
        except Exception as e:  # noqa: BLE001
            logger.warning(f'VNC disconnect error: {e}')
        finally:
            self._client = None
            self._cm = None

    @property
    def client(self) -> Any:
        return self._client

    @property
    def video(self) -> Any:
        """The asyncvnc2 Video buffer (has .width, .height, .as_rgba(), .refresh())."""
        return self._client.video if self._client else None

    @property
    def keyboard(self) -> Any:
        return self._client.keyboard if self._client else None

    @property
    def mouse(self) -> Any:
        return self._client.mouse if self._client else None

    @property
    def clipboard(self) -> Any:
        return self._client.clipboard if self._client else None

    async def screenshot(
        self, x: int = 0, y: int = 0, width: int | None = None, height: int | None = None,
    ) -> np.ndarray:
        """Take a screenshot via the client; returns 3-D RGBA numpy array."""
        return await self._client.screenshot(x, y, width, height)


async def connect_vnc(
    host: str,
    port: int = 5900,
    password: str | None = None,
) -> VNCConnection:
    """Connect to a VNC server and return the connection wrapper."""
    conn = VNCConnection()
    await conn.connect(host, port, password=password)
    return conn


async def disconnect_vnc(conn: Any) -> None:
    """Disconnect from VNC."""
    if isinstance(conn, VNCConnection):
        await conn.disconnect()
    else:
        logger.warning('Unknown VNC connection type')


def _rgba_to_png(rgba: np.ndarray, max_width: int = 0) -> tuple[bytes, int, int]:
    """Convert an RGBA numpy array to PNG bytes, optionally downscaling."""
    img = Image.fromarray(rgba, 'RGBA')
    if max_width > 0 and img.width > max_width:
        ratio = max_width / img.width
        img = img.resize((max_width, int(img.height * ratio)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue(), img.width, img.height


def _rgba_to_grayscale(rgba: np.ndarray) -> Image.Image:
    """Convert RGBA numpy array to a grayscale PIL Image (best for OCR)."""
    return Image.fromarray(rgba, 'RGBA').convert('L')


def _extract_text(rgba: np.ndarray) -> str:
    """Best-effort OCR text extraction from an RGBA framebuffer.

    Returns extracted text, or a short error message if tesseract is unavailable.
    """
    try:
        import pytesseract  # noqa: PLC0415
    except ImportError:
        return '[OCR unavailable: install pytesseract and tesseract-ocr]'

    try:
        img = _rgba_to_grayscale(rgba)
        text: str = pytesseract.image_to_string(img)
        return text.strip()
    except Exception as e:  # noqa: BLE001
        return f'[OCR error: {e}]'


def _find_text_on_screen(rgba: np.ndarray, query: str) -> list[dict[str, Any]]:
    """Locate all occurrences of *query* on screen with bounding-box coordinates.

    Uses Tesseract ``image_to_data`` to get per-word positions, then searches
    for the query (case-insensitive substring match) across individual words
    and consecutive word groups on the same line.

    Returns a list of dicts with keys: text, x, y, width, height, center_x, center_y, confidence.
    """
    try:
        import pytesseract  # noqa: PLC0415
    except ImportError:
        return [{'error': 'pytesseract not installed'}]

    try:
        img = _rgba_to_grayscale(rgba)
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    except Exception as e:  # noqa: BLE001
        return [{'error': f'OCR error: {e}'}]

    words: list[dict[str, Any]] = []
    for i in range(len(data['text'])):
        word = data['text'][i].strip()
        if not word:
            continue
        words.append({
            'text': word,
            'x': data['left'][i],
            'y': data['top'][i],
            'width': data['width'][i],
            'height': data['height'][i],
            'confidence': data['conf'][i],
            'line_num': data['line_num'][i],
            'block_num': data['block_num'][i],
        })

    query_lower = query.lower()
    results: list[dict[str, Any]] = []

    for w in words:
        if query_lower in w['text'].lower():
            cx = w['x'] + w['width'] // 2
            cy = w['y'] + w['height'] // 2
            results.append({
                'text': w['text'],
                'x': w['x'], 'y': w['y'],
                'width': w['width'], 'height': w['height'],
                'center_x': cx, 'center_y': cy,
                'confidence': w['confidence'],
            })

    if not results:
        grouped = _group_words_by_line(words)
        for line_words in grouped.values():
            line_text = ' '.join(w['text'] for w in line_words)
            if query_lower in line_text.lower():
                x = min(w['x'] for w in line_words)
                y = min(w['y'] for w in line_words)
                x2 = max(w['x'] + w['width'] for w in line_words)
                y2 = max(w['y'] + w['height'] for w in line_words)
                cx = (x + x2) // 2
                cy = (y + y2) // 2
                results.append({
                    'text': line_text,
                    'x': x, 'y': y,
                    'width': x2 - x, 'height': y2 - y,
                    'center_x': cx, 'center_y': cy,
                    'confidence': min(w['confidence'] for w in line_words),
                })

    return results


def _group_words_by_line(words: list[dict[str, Any]]) -> dict[tuple[int, int], list[dict[str, Any]]]:
    """Group word dicts by (block_num, line_num)."""
    groups: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for w in words:
        key = (w['block_num'], w['line_num'])
        groups.setdefault(key, []).append(w)
    return groups


async def capture_screenshot(
    conn: VNCConnection, max_width: int = 0, ocr: bool = False,
) -> tuple[bytes, int, int, str]:
    """Capture a full screenshot as PNG bytes via client.screenshot().

    Returns (png_bytes, width, height, ocr_text).  *ocr_text* is empty
    unless ``ocr=True``.
    """
    rgba = await conn.screenshot()
    png_bytes, w, h = _rgba_to_png(rgba, max_width)
    text = _extract_text(rgba) if ocr else ''
    return png_bytes, w, h, text


async def find_text(conn: VNCConnection, query: str) -> list[dict[str, Any]]:
    """Find text on the VNC screen and return bounding-box coordinates.

    Each match includes x, y, width, height, center_x, center_y so
    the caller can click precisely on the found element.
    """
    rgba = await conn.screenshot()
    return _find_text_on_screen(rgba, query)


async def capture_region(
    conn: VNCConnection, x: int, y: int, width: int, height: int,
) -> tuple[bytes, int, int]:
    """Capture a rectangular region as PNG bytes."""
    rgba = await conn.screenshot(x, y, width, height)
    return _rgba_to_png(rgba)


async def wait_for_screen_change(
    conn: VNCConnection,
    timeout: float = 30.0,
    poll_interval: float = 1.0,
    region: tuple[int, int, int, int] | None = None,
) -> bool:
    """Wait until the screen changes. Returns True if changed, False on timeout."""
    if region:
        x, y, w, h = region
        baseline = (await conn.screenshot(x, y, w, h)).copy()
    else:
        baseline = (await conn.screenshot()).copy()

    elapsed = 0.0
    while elapsed < timeout:
        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

        if region:
            x, y, w, h = region
            sample = await conn.screenshot(x, y, w, h)
        else:
            sample = await conn.screenshot()

        if not np.array_equal(baseline, sample):
            return True

    return False
