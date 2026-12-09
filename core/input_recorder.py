import threading
import time

from pynput import keyboard, mouse
from pynput.keyboard import KeyCode
from pynput.mouse import Controller as MouseController

KEY_NAMES = {
    "backspace": "BACKSPACE",
    "tab": "TAB",
    "enter": "ENTER",
    "shift": "SHIFT",
    "shift_l": "SHIFT",
    "shift_r": "SHIFT",
    "ctrl": "CTRL",
    "ctrl_l": "CTRL",
    "ctrl_r": "CTRL",
    "alt": "ALT",
    "alt_l": "ALT",
    "alt_r": "ALT",
    "esc": "ESC",
    "space": "SPACE",
    "left": "LEFT",
    "up": "UP",
    "right": "RIGHT",
    "down": "DOWN",
    "delete": "DELETE",
}

for i in range(1, 13):
    KEY_NAMES[f"f{i}"] = f"F{i}"


class InputRecorder:
    MOUSE_HOLD_THRESHOLD = 0.3
    MOUSE_SAMPLE_INTERVAL = 0.2

    def __init__(self, coordinate_transform=None, ignore_position=None):
        self.coordinate_transform = coordinate_transform or (lambda x, y: (x, y))
        self.ignore_position = ignore_position or (lambda x, y: False)

        self.lock = threading.RLock()
        self.mouse_controller = MouseController()

        self.keyboard_listener = None
        self.mouse_listener = None
        self.worker = None
        self.stop_event = threading.Event()

        self.recording = False
        self.events = []
        self.pressed_keys = {}

        self.mouse_down = None
        self.mouse_recording = False

    def start(self):
        with self.lock:
            if self.recording:
                return

            self.events = []
            self.pressed_keys.clear()
            self.mouse_down = None
            self.mouse_recording = False
            self.recording = True

            self.stop_event.clear()

            self.keyboard_listener = keyboard.Listener(
                on_press=self._on_key_press,
                on_release=self._on_key_release,
            )

            self.mouse_listener = mouse.Listener(
                on_click=self._on_mouse_click,
            )

            self.keyboard_listener.start()
            self.mouse_listener.start()

            self.worker = threading.Thread(
                target=self._monitor_mouse,
                daemon=True,
            )
            self.worker.start()

    def _key_name(self, key):
        if isinstance(key, KeyCode):
            if key.char and len(key.char) == 1:
                name = key.char.upper()

                if name in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
                    return name

            return None

        return KEY_NAMES.get(getattr(key, "name", ""))

    def _on_key_press(self, key):
        name = self._key_name(key)
        if not name:
            return

        with self.lock:
            if not self.recording or name in self.pressed_keys:
                return

            now = time.monotonic()

            # 有其他按鍵尚未放開，代表進入組合按鍵操作
            if self.pressed_keys:
                for pressed_key, info in self.pressed_keys.items():
                    if not info["recorded"]:
                        self._append_event(
                            info["time"],
                            {
                                "type": "key",
                                "key": pressed_key,
                                "action": "down",
                                "duration": 0,
                                "note": "",
                            },
                        )
                        info["recorded"] = True

                self.pressed_keys[name] = {
                    "time": now,
                    "recorded": True,
                }

                self._append_event(
                    now,
                    {
                        "type": "key",
                        "key": name,
                        "action": "down",
                        "duration": 0,
                        "note": "",
                    },
                )
            else:
                self.pressed_keys[name] = {
                    "time": now,
                    "recorded": False,
                }

    def _on_key_release(self, key):
        name = self._key_name(key)
        if not name:
            return

        with self.lock:
            if not self.recording or name not in self.pressed_keys:
                return

            now = time.monotonic()
            info = self.pressed_keys.pop(name)

            if not info["recorded"]:
                elapsed = now - info["time"]

                if elapsed < self.MOUSE_HOLD_THRESHOLD:
                    self._append_event(
                        info["time"],
                        {
                            "type": "key",
                            "key": name,
                            "action": "tap",
                            "duration": 0,
                            "note": "",
                        },
                    )
                    return

                self._append_event(
                    info["time"],
                    {
                        "type": "key",
                        "key": name,
                        "action": "down",
                        "duration": 0,
                        "note": "",
                    },
                )

            self._append_event(
                now,
                {
                    "type": "key",
                    "key": name,
                    "action": "up",
                    "duration": 0,
                    "note": "",
                },
            )

    def _get_position(self):
        x, y = self.mouse_controller.position

        return self.coordinate_transform(int(x), int(y))

    def _on_mouse_click(self, x, y, button, pressed):
        if button != mouse.Button.left:
            return

        if self.ignore_position(x, y):
            return

        now = time.monotonic()

        with self.lock:
            if not self.recording:
                return

            if pressed:
                if self.mouse_down is None:
                    self.mouse_down = {
                        "time": now,
                        "x": int(x),
                        "y": int(y),
                    }

            elif self.mouse_down is not None:
                if self.mouse_recording:
                    self._record_mouse_position(now)
                    self._append_event(
                        now,
                        {
                            "type": "mouse",
                            "x": self.mouse_down["last_x"],
                            "y": self.mouse_down["last_y"],
                            "action": "up",
                            "duration": 0,
                            "note": "",
                        },
                    )
                else:
                    x, y = self.coordinate_transform(
                        self.mouse_down["x"],
                        self.mouse_down["y"],
                    )
                    self._append_event(
                        self.mouse_down["time"],
                        {
                            "type": "mouse",
                            "x": x,
                            "y": y,
                            "action": "tap",
                            "duration": 0.01,
                            "note": "",
                        },
                    )

                self.mouse_down = None
                self.mouse_recording = False

    def _monitor_mouse(self):
        next_sample = None

        while not self.stop_event.wait(0.01):
            with self.lock:
                if not self.recording:
                    continue

                now = time.monotonic()

                for key, info in self.pressed_keys.items():
                    if (
                        not info["recorded"]
                        and now - info["time"] >= self.MOUSE_HOLD_THRESHOLD
                    ):
                        self._append_event(
                            info["time"],
                            {
                                "type": "key",
                                "key": key,
                                "action": "down",
                                "duration": 0,
                                "note": "",
                            },
                        )
                        info["recorded"] = True

                if self.mouse_down is None:
                    continue

                if not self.mouse_recording:
                    elapsed = now - self.mouse_down["time"]

                    if elapsed <= self.MOUSE_HOLD_THRESHOLD:
                        continue

                    self.mouse_recording = True

                    x, y = self.coordinate_transform(
                        self.mouse_down["x"],
                        self.mouse_down["y"],
                    )

                    self._append_event(
                        self.mouse_down["time"],
                        {
                            "type": "mouse",
                            "x": x,
                            "y": y,
                            "action": "down",
                            "duration": 0,
                            "note": "",
                        },
                    )

                    self._record_mouse_position(now)
                    next_sample = now + self.MOUSE_SAMPLE_INTERVAL

                elif now >= next_sample:
                    self._record_mouse_position(now)
                    next_sample = now + self.MOUSE_SAMPLE_INTERVAL

    def _record_mouse_position(self, timestamp):
        x, y = self._get_position()

        self.mouse_down["last_x"] = x
        self.mouse_down["last_y"] = y

        self._append_event(
            timestamp,
            {
                "type": "mouse",
                "x": x,
                "y": y,
                "action": "move",
                "duration": 0,
                "note": "",
            },
        )

    def _append_event(self, timestamp, command):
        self.events.append((timestamp, command))

    def stop(self):
        with self.lock:
            if not self.recording:
                return self.get_commands()

            self.recording = False
            self.stop_event.set()

        for listener in (
            self.keyboard_listener,
            self.mouse_listener,
        ):
            if listener:
                listener.stop()

        if self.worker and self.worker.is_alive():
            self.worker.join()

        with self.lock:
            now = time.monotonic()

            if self.mouse_down is not None and self.mouse_recording:
                self._record_mouse_position(now)

                self._append_event(
                    now,
                    {
                        "type": "mouse",
                        "x": self.mouse_down["last_x"],
                        "y": self.mouse_down["last_y"],
                        "action": "up",
                        "duration": 0,
                        "note": "",
                    },
                )

            self.mouse_down = None
            self.mouse_recording = False

            for key, info in self.pressed_keys.items():
                if now - info["time"] >= self.MOUSE_HOLD_THRESHOLD:
                    if not info["recorded"]:
                        self._append_event(
                            info["time"],
                            {
                                "type": "key",
                                "key": key,
                                "action": "down",
                                "duration": 0,
                                "note": "",
                            },
                        )

                    self._append_event(
                        now,
                        {
                            "type": "key",
                            "key": key,
                            "action": "up",
                            "duration": 0,
                            "note": "",
                        },
                    )

            self.pressed_keys.clear()

            return self.get_commands()

    def get_commands(self):
        events = sorted(self.events, key=lambda event: event[0])

        commands = []
        previous_time = None

        for timestamp, command in events:
            if previous_time is not None:
                elapsed = timestamp - previous_time

                if elapsed > 0.001:
                    commands.append(
                        {
                            "type": "wait",
                            "seconds": round(elapsed, 4),
                            "note": "",
                        }
                    )

            commands.append(command)
            previous_time = timestamp

        return commands
