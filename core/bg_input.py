import ctypes
import threading
import time
from ctypes import wintypes

from core.window_manager import is_window

user32 = ctypes.windll.user32

user32.PostMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.PostMessageW.restype = wintypes.BOOL

user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.ClientToScreen.restype = wintypes.BOOL

WM_ACTIVATE = 0x0006
WA_ACTIVE = 0x01

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102

WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202

KEY_MAP = {
    "BACKSPACE": 0x08,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "SHIFT": 0x10,
    "CTRL": 0x11,
    "ALT": 0x12,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "SPACE": 0x20,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "DELETE": 0x2E,
}

KEY_MAP.update({f"F{i}": 0x6F + i for i in range(1, 13)})


def resolve_key(key):
    key = key.strip().upper()

    if key in KEY_MAP:
        return KEY_MAP[key]

    if len(key) == 1 and key in ("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"):
        return ord(key)

    raise ValueError(f"不支援的按鍵：{key}")


def resolve_keys(key):
    return list(dict.fromkeys(resolve_key(part) for part in key.split("+")))


def post_message(hwnd, message, wparam, lparam):
    if not user32.PostMessageW(hwnd, message, wparam, lparam):
        raise RuntimeError("無法傳送視窗訊息")


class BackgroundInput:
    def __init__(self, frida_manager):
        self.frida = frida_manager
        self.lock = threading.Lock()
        self.pressed_keys = set()
        self.pressed_mouse = {}

    def press_key(self, hwnd, pid, key):
        with self.lock:
            if not is_window(hwnd):
                raise RuntimeError("目標視窗已關閉")

            keys = resolve_keys(key)

            if user32.GetForegroundWindow() != hwnd:
                post_message(hwnd, WM_ACTIVATE, WA_ACTIVE, 0)

            for vk in keys:
                scan = user32.MapVirtualKeyW(vk, 0)
                down_param = (scan << 16) | 1

                if vk in (0x25, 0x26, 0x27, 0x28, 0x2E):
                    down_param |= 1 << 24

                self.frida.set_key(pid, hwnd, vk, True)
                self.pressed_keys.add((hwnd, pid, vk))

                post_message(hwnd, WM_KEYDOWN, vk, down_param)

                if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A or vk == 0x20:
                    post_message(hwnd, WM_CHAR, vk, down_param)

    def release_key(self, hwnd, pid, key):
        with self.lock:
            if not is_window(hwnd):
                raise RuntimeError("目標視窗已關閉")

            for vk in reversed(resolve_keys(key)):
                scan = user32.MapVirtualKeyW(vk, 0)
                down_param = (scan << 16) | 1

                if vk in (0x25, 0x26, 0x27, 0x28, 0x2E):
                    down_param |= 1 << 24

                up_param = down_param | (1 << 30) | (1 << 31)

                try:
                    self.frida.set_key(pid, hwnd, vk, False)
                finally:
                    try:
                        post_message(hwnd, WM_KEYUP, vk, up_param)
                    finally:
                        self.pressed_keys.discard((hwnd, pid, vk))

    def _set_cursor(self, hwnd, pid, x, y):
        point = wintypes.POINT(int(x), int(y))

        if not user32.ClientToScreen(hwnd, ctypes.byref(point)):
            raise RuntimeError("無法轉換滑鼠座標")

        self.frida.set_cursor(pid, hwnd, point.x, point.y, int(x), int(y))

        return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)

    def move_mouse(self, hwnd, pid, x, y):
        with self.lock:
            if not is_window(hwnd):
                raise RuntimeError("目標視窗已關閉")

            lparam = self._set_cursor(hwnd, pid, x, y)

            if (hwnd, pid) in self.pressed_mouse:
                self.pressed_mouse[(hwnd, pid)] = (x, y)

            post_message(hwnd, WM_MOUSEMOVE, 0, lparam)

    def press_mouse(self, hwnd, pid, x, y):
        with self.lock:
            if not is_window(hwnd):
                raise RuntimeError("目標視窗已關閉")

            lparam = self._set_cursor(hwnd, pid, x, y)

            post_message(hwnd, WM_ACTIVATE, WA_ACTIVE, 0)
            time.sleep(0.02)

            post_message(hwnd, WM_LBUTTONDOWN, 1, lparam)
            self.pressed_mouse[(hwnd, pid)] = (x, y)

    def release_mouse(self, hwnd, pid, x, y):
        with self.lock:
            if not is_window(hwnd):
                raise RuntimeError("目標視窗已關閉")

            lparam = self._set_cursor(hwnd, pid, x, y)

            post_message(hwnd, WM_LBUTTONUP, 0, lparam)
            time.sleep(0.01)
            self.pressed_mouse.pop((hwnd, pid), None)

    def release_all(self):
        errors = []

        with self.lock:
            for hwnd, pid, vk in list(self.pressed_keys):
                if not is_window(hwnd):
                    self.pressed_keys.discard((hwnd, pid, vk))
                    continue

                scan = user32.MapVirtualKeyW(vk, 0)
                down_param = (scan << 16) | 1

                if vk in (0x25, 0x26, 0x27, 0x28, 0x2E):
                    down_param |= 1 << 24

                up_param = down_param | (1 << 30) | (1 << 31)

                try:
                    self.frida.set_key(pid, hwnd, vk, False)
                    post_message(hwnd, WM_KEYUP, vk, up_param)
                except Exception as error:
                    errors.append(error)
                else:
                    self.pressed_keys.discard((hwnd, pid, vk))

            for (hwnd, pid), (x, y) in list(self.pressed_mouse.items()):
                if not is_window(hwnd):
                    self.pressed_mouse.pop((hwnd, pid), None)
                    continue

                try:
                    lparam = self._set_cursor(hwnd, pid, x, y)
                    post_message(hwnd, WM_LBUTTONUP, 0, lparam)
                except Exception as error:
                    errors.append(error)
                else:
                    self.pressed_mouse.pop((hwnd, pid), None)

        return errors

    # 舊介面相容，後續由 MacroRunner 改用新介面
    def send_key(self, hwnd, pid, key, hold_ms=120, stop_event=None):
        stop_event = stop_event or threading.Event()

        if stop_event.is_set():
            return

        self.press_key(hwnd, pid, key)

        try:
            stop_event.wait(hold_ms / 1000)
        finally:
            self.release_key(hwnd, pid, key)

    def click(self, hwnd, pid, x, y, stop_event=None):
        stop_event = stop_event or threading.Event()

        if stop_event.is_set():
            return

        self.press_mouse(hwnd, pid, x, y)

        try:
            stop_event.wait(0.05)
        finally:
            self.release_mouse(hwnd, pid, x, y)
