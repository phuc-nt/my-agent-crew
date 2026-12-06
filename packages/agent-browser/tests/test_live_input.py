"""What a person does in a Live View becomes the browser's own input, placed in the page's
pixels; a body that is no input is refused."""

from __future__ import annotations

import pytest
from agent_browser.live_input import TEXT_CHARS, commands

SIZE = (1000, 500)


def test_a_click_is_a_press_and_a_release_where_the_picture_was_touched():
    sent = commands({"kind": "mouse", "x": 0.5, "y": 0.2, "button": "right"}, SIZE)

    assert [p["type"] for _, p in sent] == ["mousePressed", "mouseReleased"]
    assert {(p["x"], p["y"], p["button"], p["clickCount"]) for _, p in sent} == {
        (500.0, 100.0, "right", 1)
    }
    assert {m for m, _ in sent} == {"Input.dispatchMouseEvent"}


def test_a_move_a_wheel_a_key_and_text():
    (move,) = commands({"kind": "mouse", "type": "move", "x": 1, "y": 1}, SIZE)
    (wheel,) = commands({"kind": "wheel", "x": 0, "y": 0, "dy": 120}, SIZE)
    enter = commands({"kind": "key", "key": "Enter"}, SIZE)
    select = commands({"kind": "key", "key": "a", "type": "down", "modifiers": 2}, SIZE)
    (typed,) = commands({"kind": "text", "text": "123 456"}, SIZE)

    assert move[1] == {
        "type": "mouseMoved", "x": 1000.0, "y": 500.0, "modifiers": 0, "button": "none",
        "clickCount": 0,
    }  # fmt: skip
    assert wheel[1] | {} == {"type": "mouseWheel", "x": 0, "y": 0, "deltaX": 0, "deltaY": 120}
    assert [(p["type"], p.get("text"), p["windowsVirtualKeyCode"]) for _, p in enter] == [
        ("keyDown", "\r", 13),
        ("keyUp", None, 13),
    ]
    assert select == [
        (
            "Input.dispatchKeyEvent",
            {
                "type": "keyDown",
                "key": "a",
                "code": "",
                "windowsVirtualKeyCode": 65,
                "modifiers": 2,
            },
        )
    ]
    assert typed == ("Input.insertText", {"text": "123 456"})


@pytest.mark.parametrize(
    "body",
    [
        {"kind": "mouse", "x": 1.5, "y": 0},
        {"kind": "mouse", "x": "a", "y": 0},
        {"kind": "mouse", "x": 0, "y": 0, "type": "drag"},
        {"kind": "mouse", "x": 0, "y": 0, "button": "fourth"},
        {"kind": "wheel", "x": 0, "y": 0, "dy": "far"},
        {"kind": "key", "key": ""},
        {"kind": "key", "key": "a", "modifiers": 99},
        {"kind": "text", "text": ""},
        {"kind": "text", "text": "x" * (TEXT_CHARS + 1)},
        {"kind": "touch"},
        {},
    ],
)
def test_a_body_that_is_no_input_is_refused(body):
    with pytest.raises(ValueError):
        commands(body, SIZE)
