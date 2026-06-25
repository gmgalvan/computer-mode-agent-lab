from __future__ import annotations

import json
from dataclasses import dataclass
import os
import shutil
import subprocess


@dataclass(frozen=True)
class MousePosition:
    x: int
    y: int


@dataclass(frozen=True)
class ScreenInfo:
    index: int
    left: int
    top: int
    width: int
    height: int
    is_primary: bool

    @property
    def center(self) -> MousePosition:
        return MousePosition(
            x=self.left + self.width // 2,
            y=self.top + self.height // 2,
        )


class MouseController:
    """Move the mouse and read its current position."""

    def __init__(self, pause: float = 0.0) -> None:
        self.pause = pause

    def position(self) -> MousePosition:
        if self._use_windows_backend():
            x, y = self._run_windows_mouse_script("position").split(",")
            return MousePosition(x=int(x), y=int(y))

        pyautogui = self._load_pyautogui()
        point = pyautogui.position()
        return MousePosition(x=point.x, y=point.y)

    def move_to(self, x: int, y: int, duration: float = 0.0) -> MousePosition:
        if self._use_windows_backend():
            self._run_windows_mouse_script("move_to", x=x, y=y)
            return self.position()

        pyautogui = self._load_pyautogui()
        pyautogui.moveTo(x, y, duration=duration)
        return self.position()

    def move_by(self, dx: int, dy: int, duration: float = 0.0) -> MousePosition:
        if self._use_windows_backend():
            current = self.position()
            return self.move_to(current.x + dx, current.y + dy, duration=duration)

        pyautogui = self._load_pyautogui()
        pyautogui.moveRel(dx, dy, duration=duration)
        return self.position()

    def click(self, x: int | None = None, y: int | None = None) -> MousePosition:
        if self._use_windows_backend():
            if x is not None and y is not None:
                self.move_to(x, y)
            self._run_windows_mouse_script("click")
            return self.position()

        pyautogui = self._load_pyautogui()
        pyautogui.click(x=x, y=y)
        return self.position()

    def screens(self) -> list[ScreenInfo]:
        if self._use_windows_backend():
            output = self._run_windows_screens_script()
            raw_screens = json.loads(output)
            if isinstance(raw_screens, dict):
                raw_screens = [raw_screens]

            return [
                ScreenInfo(
                    index=index,
                    left=int(screen["Left"]),
                    top=int(screen["Top"]),
                    width=int(screen["Width"]),
                    height=int(screen["Height"]),
                    is_primary=bool(screen["Primary"]),
                )
                for index, screen in enumerate(raw_screens, start=1)
            ]

        pyautogui = self._load_pyautogui()
        width, height = pyautogui.size()
        return [
            ScreenInfo(
                index=1,
                left=0,
                top=0,
                width=width,
                height=height,
                is_primary=True,
            )
        ]

    def move_to_screen_center(
        self,
        screen_index: int,
        duration: float = 0.0,
    ) -> MousePosition:
        for screen in self.screens():
            if screen.index == screen_index:
                return self.move_to(screen.center.x, screen.center.y, duration=duration)

        raise ValueError(f"Screen {screen_index} was not found")

    def _use_windows_backend(self) -> bool:
        return "WSL_DISTRO_NAME" in os.environ and shutil.which("powershell.exe") is not None

    def _run_windows_mouse_script(self, action: str, x: int = 0, y: int = 0) -> str:
        script = f"""
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class MouseApi {{
    [DllImport("user32.dll")]
    public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")]
    public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);
}}
'@
$action = "{action}"
if ($action -eq "position") {{
    $point = [System.Windows.Forms.Cursor]::Position
    Write-Output "$($point.X),$($point.Y)"
}} elseif ($action -eq "move_to") {{
    [MouseApi]::SetCursorPos({x}, {y}) | Out-Null
}} elseif ($action -eq "click") {{
    [MouseApi]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    [MouseApi]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
}}
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip()

    def _run_windows_screens_script(self) -> str:
        script = """
Add-Type -AssemblyName System.Windows.Forms
[System.Windows.Forms.Screen]::AllScreens | ForEach-Object {
    [PSCustomObject]@{
        Left = $_.Bounds.Left
        Top = $_.Bounds.Top
        Width = $_.Bounds.Width
        Height = $_.Bounds.Height
        Primary = $_.Primary
    }
} | ConvertTo-Json
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", script],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip()

    def _load_pyautogui(self):
        import pyautogui

        pyautogui.PAUSE = self.pause
        return pyautogui
