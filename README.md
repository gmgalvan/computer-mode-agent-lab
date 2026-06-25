# Computer Mode Selfmade

Self-made computer mode experiment in Python.

The project is building toward this loop:

```text
take screenshot -> ask Bedrock what to do/where to point -> move mouse
```

The current active test captures the screen, sends the image to Bedrock, asks it to find:

```text
aqui -> []
```

Then it tries to move the mouse inside the `[]`.

## Project Status

Working pieces:

```text
Screenshot capture works in WSL through Windows PowerShell.
Mouse movement works in WSL through Windows user32.dll.
Multiple screens are detected through Windows Forms.
Bedrock chat works with the Claude inference profile.
Bedrock image-to-coordinate flow is wired in.
```

Still improving:

```text
Bedrock vision almost found the target, but the first attempt was not precise enough.
The coordinate output now uses Bedrock toolConfig to force structured output.
Prompting still needs refinement so the model targets the visible app content, not nearby source code text.
```

## Files

```text
main.py                 Current test runner.
screenshot.py           Screenshot capture class and screenshot metadata.
mouse.py                Mouse movement and screen detection class.
bedrock.py              Bedrock Claude client.
docs/bedrock.md         Bedrock model/account notes.
docs/mouse-control.md   WSL mouse control notes.
docs/vision-to-mouse.md Screenshot -> Bedrock -> mouse flow notes.
```

## Python Setup

This project uses `uv`.

```bash
uv venv
source .venv/bin/activate
uv sync
```

Python dependencies tracked in `pyproject.toml`:

```text
boto3>=1.34.0
mss>=9.0.1
pyautogui>=0.9.54
```

## System Dependencies

On Linux, Python may need native screenshot tools if `mss` returns a black image or cannot access the display.

Install one or both:

```bash
sudo apt-get update
sudo apt-get install -y gnome-screenshot
sudo apt-get install -y grim
```

Other supported Linux screenshot tools in the code:

```text
spectacle
scrot
maim
import
```

## WSL Notes

This project is currently being developed in WSL2/WSLg.

Important discovery:

```text
mss and gnome-screenshot can exist but still fail or return black images in WSL.
The working screenshot path here is Windows PowerShell.
The working mouse path here is Windows user32.dll through PowerShell.
```

Check that PowerShell is reachable from WSL:

```bash
powershell.exe -NoProfile -Command '$PSVersionTable.PSVersion'
```

## Screenshot Test

The screenshot function is currently commented in `main.py`, but can be enabled:

```python
# test_screenshot()
```

It saves:

```text
screenshot.png
```

Current verified screenshot output:

```text
screenshot.png: PNG image data, 3385 x 2304, 8-bit/color RGBA, non-interlaced
```

To inspect a generated screenshot:

```bash
ls -lh screenshot.png
file screenshot.png
xdg-open screenshot.png
```

## Mouse Tests

The old mouse tests are still in `main.py` and can be uncommented:

```python
# test_mouse_movement()
# test_mouse_between_screens()
```

`test_mouse_between_screens()` detects monitors and moves the cursor between screen centers.

Screen detection comes from Windows:

```powershell
[System.Windows.Forms.Screen]::AllScreens
```

Mouse movement uses:

```text
SetCursorPos(x, y)
```

More detail:

```text
docs/mouse-control.md
```

## Bedrock

The Bedrock client lives in:

```text
bedrock.py
```

Direct model ID requested for this project:

```text
anthropic.claude-sonnet-4-5-20250929-v1:0
```

Bedrock rejected direct on-demand usage for that model, so the code now defaults to this inference profile:

```text
us.anthropic.claude-sonnet-4-5-20250929-v1:0
```

Override the model or inference profile:

```bash
export BEDROCK_MODEL_ID="us.anthropic.claude-sonnet-4-5-20250929-v1:0"
python main.py
```

Check which AWS account is active:

```bash
aws sts get-caller-identity
```

List available inference profiles:

```bash
aws bedrock list-inference-profiles --region us-east-1 --output table
```

More detail:

```text
docs/bedrock.md
```

## Current Active Flow

`main.py` currently runs:

```python
move_mouse_to_brackets()
```

That function:

```text
1. Captures the full virtual desktop.
2. Saves the image as screenshot.png.
3. Sends the PNG to Bedrock.
4. Asks Bedrock to find the center of [] after "aqui ->".
5. Expects structured coordinates through Bedrock toolConfig.
6. Converts image coordinates to desktop coordinates.
7. Moves the mouse to that point.
```

Run:

```bash
python main.py
```

Expected Bedrock coordinate format:

```json
{
  "found": true,
  "x": 123,
  "y": 456,
  "reason": "short reason"
}
```

If not found:

```json
{
  "found": false,
  "x": 0,
  "y": 0,
  "reason": "not found"
}
```

More detail:

```text
docs/vision-to-mouse.md
```

## Git Ignore

Generated/local files are ignored, including:

```text
.venv/
__pycache__/
.env
screenshot.png
screenshots/
*.log
```
