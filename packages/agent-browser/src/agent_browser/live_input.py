"""What a person does in a Live View, turned into the browser's own input: a pointer, a
wheel, a key, a piece of text. Nothing here keeps, logs or tells what was typed."""

from __future__ import annotations

from typing import Any

TEXT_CHARS = 2000
BUTTONS = ("left", "right", "middle", "none")
MOUSE = {"down": "mousePressed", "up": "mouseReleased", "move": "mouseMoved"}
KEYS = {"down": ("keyDown",), "up": ("keyUp",), "press": ("keyDown", "keyUp")}
# The keys a page tells apart by their code, not by a character they type.
CODES = {
    "Enter": 13,
    "Backspace": 8,
    "Tab": 9,
    "Escape": 27,
    "Delete": 46,
    "Home": 36,
    "End": 35,
    "PageUp": 33,
    "PageDown": 34,
    "ArrowLeft": 37,
    "ArrowUp": 38,
    "ArrowRight": 39,
    "ArrowDown": 40,
    " ": 32,
}


def _at(body: dict[str, Any], size: tuple[int, int]) -> tuple[float, float]:
    """A point given as a share of the picture (0 to 1 across, 0 to 1 down), in the page's
    own pixels."""
    try:
        x, y = float(body["x"]), float(body["y"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("x and y are numbers from 0 to 1") from exc
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("x and y are numbers from 0 to 1")
    return x * size[0], y * size[1]


def _modifiers(body: dict[str, Any]) -> int:
    value = body.get("modifiers", 0)
    if not isinstance(value, int) or not 0 <= value <= 15:
        raise ValueError("modifiers is a number from 0 to 15")
    return value


def _mouse(body: dict[str, Any], size: tuple[int, int]) -> list[tuple[str, dict]]:
    x, y = _at(body, size)
    button = str(body.get("button") or "left")
    if button not in BUTTONS:
        raise ValueError(f"button must be one of {', '.join(BUTTONS)}")
    kind = str(body.get("type") or "click")
    steps = ["down", "up"] if kind == "click" else [kind]
    if any(step not in MOUSE for step in steps):
        raise ValueError("type must be down, up, move or click")
    clicks = int(body.get("clicks") or 1)
    common = {"x": x, "y": y, "modifiers": _modifiers(body)}
    return [
        (
            "Input.dispatchMouseEvent",
            {
                "type": MOUSE[step],
                **common,
                "button": "none" if step == "move" else button,
                "clickCount": 0 if step == "move" else clicks,
            },
        )
        for step in steps
    ]


def _wheel(body: dict[str, Any], size: tuple[int, int]) -> list[tuple[str, dict]]:
    x, y = _at(body, size)
    try:
        dx, dy = float(body.get("dx") or 0), float(body.get("dy") or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError("dx and dy are numbers") from exc
    event = {"type": "mouseWheel", "x": x, "y": y, "deltaX": dx, "deltaY": dy}
    return [("Input.dispatchMouseEvent", event)]


def _key(body: dict[str, Any]) -> list[tuple[str, dict]]:
    key = str(body.get("key") or "")
    if not key or len(key) > 20:
        raise ValueError("key names one key")
    kind = str(body.get("type") or "press")
    if kind not in KEYS:
        raise ValueError("type must be press, down or up")
    code = CODES.get(key) or (ord(key.upper()) if len(key) == 1 and key.isalnum() else 0)
    event = {
        "key": key,
        "code": str(body.get("code") or ""),
        "windowsVirtualKeyCode": code,
        "modifiers": _modifiers(body),
    }
    typed = "\r" if key == "Enter" else ""
    out = []
    for step in KEYS[kind]:
        extra = {"text": typed} if typed and step == "keyDown" else {}
        out.append(("Input.dispatchKeyEvent", {"type": step, **event, **extra}))
    return out


def _text(body: dict[str, Any]) -> list[tuple[str, dict]]:
    text = body.get("text")
    if not isinstance(text, str) or not text or len(text) > TEXT_CHARS:
        raise ValueError(f"text is 1 to {TEXT_CHARS} characters")
    return [("Input.insertText", {"text": text})]


def commands(body: dict[str, Any], size: tuple[int, int]) -> list[tuple[str, dict]]:
    """The browser's commands for one thing a person did, or ValueError for a body that is
    not one. `size` is the page's width and height in its own pixels."""
    kind = body.get("kind")
    if kind == "mouse":
        return _mouse(body, size)
    if kind == "wheel":
        return _wheel(body, size)
    if kind == "key":
        return _key(body)
    if kind == "text":
        return _text(body)
    raise ValueError("kind must be mouse, wheel, key or text")
