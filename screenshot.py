from __future__ import annotations

import struct
import base64
import json
import os
import shutil
import subprocess
import tempfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from mss import mss
from mss.exception import ScreenShotError


@dataclass(frozen=True)
class ScreenshotResult:
    image_bytes: bytes
    left: int
    top: int
    width: int
    height: int

    def image_to_screen(self, x: int, y: int) -> tuple[int, int]:
        return self.left + x, self.top + y


class ScreenshotCapture:
    """Capture a screenshot and return it as PNG bytes or save it to disk."""

    def __init__(self, monitor: int = 1) -> None:
        self.monitor = monitor

    def capture(self, save_path: Optional[str | Path] = None) -> bytes:
        """
        Capture a screenshot.

        Args:
            save_path: If provided, the PNG screenshot is written to this path.

        Returns:
            PNG image bytes.
        """
        result = self.capture_result(save_path=save_path)
        return result.image_bytes

    def capture_result(self, save_path: Optional[str | Path] = None) -> ScreenshotResult:
        result = self._capture_with_windows_powershell()
        if result is None:
            result = self._capture_with_system_tool()
        if result is None:
            result = self._capture_with_mss()

        if save_path is not None:
            Path(save_path).write_bytes(result.image_bytes)

        return result

    def _capture_with_windows_powershell(self) -> ScreenshotResult | None:
        if "WSL_DISTRO_NAME" not in os.environ:
            return None

        powershell = shutil.which("powershell.exe")
        if powershell is None:
            return None

        script = """
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$bounds = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bitmap = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
$graphics = [System.Drawing.Graphics]::FromImage($bitmap)
$graphics.CopyFromScreen($bounds.Left, $bounds.Top, 0, 0, $bounds.Size)
$stream = New-Object System.IO.MemoryStream
$bitmap.Save($stream, [System.Drawing.Imaging.ImageFormat]::Png)
$graphics.Dispose()
$bitmap.Dispose()
[PSCustomObject]@{
    Left = $bounds.Left
    Top = $bounds.Top
    Width = $bounds.Width
    Height = $bounds.Height
    ImageBase64 = [Convert]::ToBase64String($stream.ToArray())
} | ConvertTo-Json -Compress
"""

        try:
            result = subprocess.run(
                [powershell, "-NoProfile", "-Command", script],
                check=True,
                capture_output=True,
                timeout=15,
                text=True,
            )
            payload = json.loads(result.stdout.strip())
            png_bytes = base64.b64decode(payload["ImageBase64"])
            if self._looks_like_png(png_bytes):
                return ScreenshotResult(
                    image_bytes=png_bytes,
                    left=int(payload["Left"]),
                    top=int(payload["Top"]),
                    width=int(payload["Width"]),
                    height=int(payload["Height"]),
                )
        except (OSError, ValueError, KeyError, json.JSONDecodeError, subprocess.SubprocessError):
            return None

        return None

    def _capture_with_system_tool(self) -> ScreenshotResult | None:
        commands = [
            ["grim"],
            ["gnome-screenshot", "-f"],
            ["spectacle", "--background", "--nonotify", "--output"],
            ["scrot"],
            ["maim"],
            ["import", "-window", "root"],
        ]

        for command in commands:
            if shutil.which(command[0]) is None:
                continue

            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp_path = Path(tmp.name)

            try:
                subprocess.run(
                    [*command, str(tmp_path)],
                    check=True,
                    capture_output=True,
                    timeout=10,
                )
                png_bytes = tmp_path.read_bytes()
                if self._looks_like_png(png_bytes):
                    width, height = self._png_size(png_bytes)
                    return ScreenshotResult(
                        image_bytes=png_bytes,
                        left=0,
                        top=0,
                        width=width,
                        height=height,
                    )
            except (OSError, subprocess.SubprocessError):
                continue
            finally:
                tmp_path.unlink(missing_ok=True)

        return None

    def _capture_with_mss(self) -> ScreenshotResult:
        try:
            with mss() as grabber:
                monitor = grabber.monitors[self.monitor]
                shot = grabber.grab(monitor)
                if self._looks_blank_pixels(shot.bgra):
                    raise RuntimeError("capture returned only blank pixels")
                png_bytes = self._to_png_bytes(shot.bgra, shot.size[0], shot.size[1])
        except (ScreenShotError, OSError, RuntimeError) as exc:
            raise RuntimeError(
                self._backend_error_message(exc)
            ) from exc

        return ScreenshotResult(
            image_bytes=png_bytes,
            left=int(monitor.get("left", 0)),
            top=int(monitor.get("top", 0)),
            width=shot.size[0],
            height=shot.size[1],
        )

    @staticmethod
    def _to_png_bytes(bgra: bytes, width: int, height: int) -> bytes:
        # Convert BGRA pixels from mss into PNG-compatible RGBA rows.
        rgba = bytearray(len(bgra))
        rgba[0::4] = bgra[2::4]
        rgba[1::4] = bgra[1::4]
        rgba[2::4] = bgra[0::4]
        rgba[3::4] = bgra[3::4]

        stride = width * 4
        raw = bytearray()
        for row in range(height):
            start = row * stride
            raw.append(0)
            raw.extend(rgba[start : start + stride])

        def chunk(kind: bytes, data: bytes) -> bytes:
            return (
                struct.pack(">I", len(data))
                + kind
                + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
            )

        return b"".join(
            [
                b"\x89PNG\r\n\x1a\n",
                chunk(
                    b"IHDR",
                    struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0),
                ),
                chunk(b"IDAT", zlib.compress(bytes(raw), level=9)),
                chunk(b"IEND", b""),
            ]
        )

    @staticmethod
    def _looks_blank_pixels(bgra: bytes) -> bool:
        # Blank screenshots usually come back as all-zero pixel buffers.
        return not bgra or all(byte == 0 for byte in bgra)

    @staticmethod
    def _looks_like_png(data: bytes) -> bool:
        return data.startswith(b"\x89PNG\r\n\x1a\n")

    @staticmethod
    def _png_size(data: bytes) -> tuple[int, int]:
        if not ScreenshotCapture._looks_like_png(data):
            raise ValueError("data is not a PNG image")
        return struct.unpack(">II", data[16:24])

    @staticmethod
    def _backend_error_message(exc: Exception) -> str:
        display = os.environ.get("DISPLAY")
        wayland = os.environ.get("WAYLAND_DISPLAY")
        session = os.environ.get("XDG_SESSION_TYPE")
        available_tools = [
            tool
            for tool in ("grim", "gnome-screenshot", "spectacle", "scrot", "maim", "import")
            if shutil.which(tool) is not None
        ]
        return (
            "Screenshot capture failed in this session. "
            f"DISPLAY={display!r}, WAYLAND_DISPLAY={wayland!r}, XDG_SESSION_TYPE={session!r}. "
            "This usually means the active desktop backend is not reachable from Python. "
            f"Available screenshot tools: {available_tools or 'none'}. "
            "On Linux, install a native screenshot tool such as `grim`, `gnome-screenshot`, "
            "`spectacle`, `scrot`, or `maim`, or run the app in a desktop session that allows capture. "
            f"Original error: {exc}"
        )
