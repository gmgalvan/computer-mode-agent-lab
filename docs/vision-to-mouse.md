# Vision To Mouse Flow

This flow lets the program look at the screen, ask Bedrock where a target is, and move the mouse there.

## Current Goal

Find text like:

```text
aqui -> []
```

Then move the mouse inside the `[]`.

## Flow

```text
1. ScreenshotCapture captures the full screen.
2. BedrockClaudeClient sends the PNG to Bedrock.
3. Bedrock returns strict JSON with image coordinates for the center of [].
4. Python validates that the coordinates are inside the screenshot.
5. ScreenshotResult maps image coordinates to desktop coordinates.
6. MouseController moves the mouse to that desktop point.
```

## Bedrock Coordinate Format

Bedrock is called with `toolConfig`, so the model is forced to provide structured coordinates through a tool named:

```text
report_target_coordinates
```

The tool input has this shape:

```json
{
  "found": true,
  "x": 123,
  "y": 456,
  "reason": "short reason"
}
```

If the brackets are not visible, it should return:

```json
{
  "found": false,
  "x": 0,
  "y": 0,
  "reason": "not found"
}
```

## Current Accuracy Notes

The first image test almost worked: Bedrock understood the task and looked for `aqui -> []`, but it answered with a long text explanation instead of clean coordinates.

It also appeared to focus on nearby source code text instead of the exact visible target. That means the visual reasoning was in the right area, but the result was not precise enough to move the mouse safely.

Because of that, the code now uses a structured Bedrock tool call instead of relying only on prompt instructions. The tool forces the response into fields Python can validate:

```text
found
x
y
reason
```

The current safety behavior is:

```text
1. If Bedrock returns found=false, Python does not move the mouse.
2. If x or y are outside the screenshot bounds, Python raises an error.
3. If Bedrock does not return structured coordinates, Python raises an error.
```

This is still an early version. The next improvement is to make the target description more specific, for example by asking for the brackets in the visible app content instead of brackets inside source code.

## Why Coordinate Mapping Is Needed

Bedrock sees the screenshot as an image.
Its coordinates start at the top-left corner of that PNG:

```text
image x=0, y=0
```

The mouse uses Windows desktop coordinates.
With multiple screens, the desktop can start at a negative origin:

```text
desktop left=-1465, top=-1224
```

So the code maps coordinates like this:

```python
screen_x = screenshot.left + image_x
screen_y = screenshot.top + image_y
```

This happens through:

```python
screenshot.image_to_screen(point.x, point.y)
```

## Active Main Test

`main.py` currently runs:

```python
move_mouse_to_brackets()
```

The older tests are still available but commented:

```python
# test_screenshot()
# test_mouse_movement()
# test_mouse_between_screens()
# test_bedrock()
```

Run it with:

```bash
python main.py
```
