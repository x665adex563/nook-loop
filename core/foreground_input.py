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

KEY_MAP.update({f"F{i}": getattr(Key, f"f{i}") for i in range(1, 13)})


def resolve_key(key):
    key = key.strip().upper()

    if key in KEY_MAP:
        return KEY_MAP[key]

    if len(key) == 1 and key in ("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"):
        return key.lower()

    raise ValueError(f"不支援的按鍵：{key}")


def resolve_keys(key):
    return list(dict.fromkeys(resolve_key(part) for part in key.split("+")))


class ForegroundInput:
    def __init__(self):
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        self.lock = threading.Lock()
        self.pressed_keys = set()
        self.pressed_mouse = None

    def press_key(self, key):
        with self.lock:
            for key in resolve_keys(key):
                self.keyboard.press(key)
                self.pressed_keys.add(key)

    def release_key(self, key):
        with self.lock:
            for key in reversed(resolve_keys(key)):
                self.keyboard.release(key)
                self.pressed_keys.discard(key)

    def press_mouse(self, x, y):
        with self.lock:
            self.mouse.position = (int(x), int(y))
            self.mouse.press(Button.left)
            self.pressed_mouse = (int(x), int(y))

    def release_mouse(self, x, y):
        with self.lock:
            self.mouse.position = (int(x), int(y))
            self.mouse.release(Button.left)
            self.pressed_mouse = None

    def move_mouse(self, x, y):
        with self.lock:
            self.mouse.position = (int(x), int(y))

            if self.pressed_mouse is not None:
                self.pressed_mouse = (int(x), int(y))

    def click_current_position(self):
        with self.lock:
            self.mouse.press(Button.left)
            self.pressed_mouse = True
            self.mouse.release(Button.left)
            self.pressed_mouse = None

    def release_all(self):
        errors = []

        with self.lock:
            for key in list(self.pressed_keys):
                try:
                    self.keyboard.release(key)
                except Exception as error:
                    errors.append(error)
                else:
                    self.pressed_keys.discard(key)

            if self.pressed_mouse is not None:
                try:
                    self.mouse.release(Button.left)
                except Exception as error:
                    errors.append(error)
                else:
                    self.pressed_mouse = None

        return errors
