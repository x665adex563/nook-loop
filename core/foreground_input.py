import threading

from pynput.keyboard import Controller as KeyboardController, Key
from pynput.mouse import Button, Controller as MouseController


KEY_MAP = {
    "BACKSPACE": Key.backspace,
    "TAB": Key.tab,
    "ENTER": Key.enter,
    "SHIFT": Key.shift,
    "CTRL": Key.ctrl,
    "ALT": Key.alt,
    "ESC": Key.esc,
    "ESCAPE": Key.esc,
    "SPACE": Key.space,
    "LEFT": Key.left,
    "UP": Key.up,
    "RIGHT": Key.right,
    "DOWN": Key.down,
    "DELETE": Key.delete,
}

KEY_MAP.update({
    f"F{i}": getattr(Key, f"f{i}")
    for i in range(1, 13)
})


def resolve_key(key):
    key = key.strip().upper()

    if key in KEY_MAP:
        return KEY_MAP[key]

    if len(key) == 1 and key in (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    ):
        return key.lower()

    raise ValueError(f"不支援的按鍵：{key}")


def resolve_keys(key):
    return list(dict.fromkeys(
        resolve_key(part)
        for part in key.split("+")
    ))


class ForegroundInput:
    def __init__(self):
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        self.lock = threading.Lock()

    def send_key(self, key, hold_ms=120, stop_event=None):
        if stop_event is None:
            stop_event = threading.Event()

        keys = resolve_keys(key)

        with self.lock:
            pressed = []

            try:
                for key in keys:
                    if stop_event.is_set():
                        return

                    self.keyboard.press(key)
                    pressed.append(key)

                stop_event.wait(hold_ms / 1000)

            finally:
                for key in reversed(pressed):
                    self.keyboard.release(key)

    def click(self, x, y, stop_event=None):
        if stop_event is None:
            stop_event = threading.Event()

        with self.lock:
            if stop_event.is_set():
                return

            self.mouse.position = (int(x), int(y))

            if stop_event.wait(0.02):
                return

            self.mouse.press(Button.left)

            try:
                stop_event.wait(0.05)

            finally:
                self.mouse.release(Button.left)
