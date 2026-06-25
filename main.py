from __future__ import annotations

import sys
import time

from bedrock import BedrockClaudeClient
from mouse import MouseController
from screenshot import ScreenshotCapture


def test_screenshot(save_path: str = "screenshot.png", monitor: int = 1) -> None:
    capture = ScreenshotCapture(monitor=monitor)
    try:
        image_bytes = capture.capture(save_path=save_path)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(f"Captured screenshot: {len(image_bytes)} bytes")
    print(f"Saved to: {save_path}")


def test_mouse_movement() -> None:
    mouse = MouseController()

    start = mouse.position()
    print(f"Mouse start position: x={start.x}, y={start.y}")

    end = mouse.move_by(dx=100, dy=0, duration=0.25)
    print(f"Mouse end position: x={end.x}, y={end.y}")


def test_mouse_between_screens() -> None:
    mouse = MouseController()
    screens = mouse.screens()

    for screen in screens:
        center = screen.center
        primary = " primary" if screen.is_primary else ""
        print(
            f"Screen {screen.index}{primary}: "
            f"left={screen.left}, top={screen.top}, "
            f"width={screen.width}, height={screen.height}, "
            f"center=({center.x}, {center.y})"
        )

    if not screens:
        print("No screens found")
        return

    first = mouse.move_to_screen_center(screens[0].index)
    print(f"Moved to screen {screens[0].index}: x={first.x}, y={first.y}")

    if len(screens) < 2:
        print("Only one screen found")
        return

    time.sleep(1)
    second = mouse.move_to_screen_center(screens[1].index)
    print(f"Moved to screen {screens[1].index}: x={second.x}, y={second.y}")


def test_bedrock() -> None:
    client = BedrockClaudeClient()
    try:
        response = client.chat("hola como estas?")
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    except Exception as exc:
        print(f"Bedrock error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print(response.text)


def move_mouse_to_brackets() -> None:
    screenshot = ScreenshotCapture().capture_result(save_path="screenshot.png")
    print(
        "Captured screenshot: "
        f"{screenshot.width}x{screenshot.height}, "
        f"origin=({screenshot.left}, {screenshot.top})"
    )

    client = BedrockClaudeClient()
    mouse = MouseController()

    try:
        point = client.find_brackets_center(
            screenshot.image_bytes,
            image_width=screenshot.width,
            image_height=screenshot.height,
            instruction=(
                "Find the empty brackets [] after the text that says "
                "'aqui ->'. Choose a point inside the brackets."
            ),
        )
    except Exception as exc:
        print(f"Bedrock error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    if not point.found:
        print(f"Bedrock did not find brackets: {point.reason}", file=sys.stderr)
        raise SystemExit(1)

    screen_x, screen_y = screenshot.image_to_screen(point.x, point.y)
    print(
        "Bedrock image coordinates: "
        f"x={point.x}, y={point.y}. Reason: {point.reason}"
    )
    print(f"Mouse screen coordinates: x={screen_x}, y={screen_y}")

    moved = mouse.move_to(screen_x, screen_y)
    print(f"Moved mouse to: x={moved.x}, y={moved.y}")


def main() -> None:
    # test_screenshot()
    # test_mouse_movement()
    # test_mouse_between_screens()
    # test_bedrock()
    move_mouse_to_brackets()


if __name__ == "__main__":
    main()
