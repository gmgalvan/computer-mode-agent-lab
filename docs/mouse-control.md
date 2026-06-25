# Mouse Control In WSL

This project runs Python inside WSL, but the real desktop belongs to Windows.
Because of that, mouse control uses Windows APIs when WSL is detected.

## Flow

```text
Python -> powershell.exe -> Windows Forms / user32.dll -> Windows desktop
```

The user still runs Python normally:

```bash
python main.py
```

Python handles the PowerShell call internally.

## Detecting Screens

The code asks Windows for the real monitor layout with:

```powershell
[System.Windows.Forms.Screen]::AllScreens
```

This happens from Python in `mouse.py`, inside:

```python
_run_windows_screens_script()
```

Python executes PowerShell with:

```python
subprocess.run(
    ["powershell.exe", "-NoProfile", "-Command", script],
    ...
)
```

Windows returns each screen with:

```text
Left
Top
Width
Height
Primary
```

Those values become `ScreenInfo` objects in Python.

## Virtual Desktop Coordinates

Windows treats all monitors as one large virtual desktop.
Each monitor is a rectangle inside that virtual desktop.

Coordinates can be negative if a monitor is placed left of, or above, the primary monitor.

Example:

```text
Screen 1 primary: left=0, top=0, width=1920, height=1080
Screen 2: left=-1465, top=-1224, width=1465, height=1224
```

The center of a screen is calculated with:

```python
center_x = left + width // 2
center_y = top + height // 2
```

That is exposed as:

```python
screen.center
```

## Moving The Mouse

In WSL, the code moves the mouse with the Windows `user32.dll` API:

```c
SetCursorPos(x, y)
```

This happens from Python in `mouse.py`, inside:

```python
_run_windows_mouse_script()
```

The high-level Python methods are:

```python
mouse.move_to(x, y)
mouse.move_by(dx, dy)
mouse.move_to_screen_center(1)
mouse.move_to_screen_center(2)
```

## Current Test

`main.py` currently runs:

```python
test_mouse_between_screens()
```

That test:

```text
1. Gets all screens from Windows.
2. Prints each screen position and size.
3. Moves the mouse to the center of screen 1.
4. Waits 1 second.
5. Moves the mouse to the center of screen 2, if available.
```

Run it with:

```bash
python main.py
```
