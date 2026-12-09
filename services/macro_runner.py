import threading
import math
from pathlib import Path

from core.window_manager import find_window, is_window
from core.frida_bg import FridaManager
from core.bg_input import BackgroundInput
from core.foreground_input import ForegroundInput


class MacroRunner:
    def __init__(self, log_callback=None):
        self.log_callback = log_callback or print

        self.frida = FridaManager()
        self.bg_input = BackgroundInput(self.frida)
        self.foreground_input = ForegroundInput()

        self.lock = threading.RLock()
        self.tasks = {}

    def log(self, message):
        self.log_callback(message)

    def start(self, macros):
        if not macros:
            return False

        started = False

        for path, macro in macros.items():
            if self.start_macro(path, macro):
                started = True

        return started

    def start_macro(self, path, macro):
        path = Path(path).resolve()

        with self.lock:
            if path in self.tasks:
                return False

            stop_event = threading.Event()

            thread = threading.Thread(
                target=self._run_task, args=(path, macro, stop_event), daemon=True
            )

            self.tasks[path] = {"thread": thread, "stop_event": stop_event}

            thread.start()

            return True

    def _run_task(self, path, macro, stop_event):
        try:
            self._run_macro(macro, stop_event)

        finally:
            with self.lock:
                self.tasks.pop(path, None)

                if not self.tasks:
                    try:
                        for input_handler in (
                            self.bg_input,
                            self.foreground_input,
                        ):
                            try:
                                for error in input_handler.release_all():
                                    self.log(f"按鍵釋放失敗：{error}")
                            except Exception as error:
                                self.log(f"按鍵釋放失敗：{error}")

                        try:
                            for error in self.frida.detach_all():
                                self.log(f"資源釋放失敗：{error}")
                        except Exception as error:
                            self.log(f"資源釋放失敗：{error}")

                    finally:
                        self.log("所有巨集已結束")

    def _run_macro(self, macro, stop_event):
        name = macro["name"]

        try:
            execution_mode = macro.get("execution_mode", "background")

            if execution_mode == "background":
                window = find_window(macro.get("window_title", ""))

                if window is None:
                    raise RuntimeError("找不到唯一的目標視窗")

                hwnd = window["hwnd"]
                pid = window["pid"]
                input_handler = self.bg_input

            elif execution_mode == "foreground":
                hwnd = None
                pid = None
                input_handler = self.foreground_input

            else:
                raise ValueError("無效的執行模式")

            mouse_position = {"x": None, "y": None}
            commands = macro.get("commands", [])
            repeat = macro.get("repeat", {})
            mode = repeat.get("mode", "once")

            if not commands:
                self.log(f"{name}：沒有指令，已跳過")
                return

            if mode not in ("once", "interval", "loop", "timed"):
                raise ValueError("無效的執行方式")

            timer = None

            if mode == "timed":
                duration = self._duration(repeat.get("interval", 30))

                timer = threading.Timer(duration, stop_event.set)

            self.log(f"{name}：開始執行")

            if timer:
                timer.start()

            try:
                while not stop_event.is_set():
                    index = 0

                    while index < len(commands):
                        if stop_event.is_set():
                            break

                        if execution_mode == "background" and not is_window(hwnd):
                            raise RuntimeError("目標視窗已關閉")

                        command = commands[index]

                        if command["type"] == "repeat_range":
                            range_count = command.get("range_count", 0)
                            repeat_count = int(command.get("count", 1))

                            start = index + 1
                            end = min(start + range_count, len(commands))

                            for _ in range(repeat_count):
                                for ranged_command in commands[start:end]:
                                    if stop_event.is_set():
                                        break

                                    if (
                                        execution_mode == "background"
                                        and not is_window(hwnd)
                                    ):
                                        raise RuntimeError("目標視窗已關閉")

                                    self._execute_command(
                                        input_handler,
                                        execution_mode,
                                        hwnd,
                                        pid,
                                        ranged_command,
                                        stop_event,
                                        mouse_position,
                                    )

                                if stop_event.is_set():
                                    break

                            index = end

                        self._execute_command(
                            input_handler,
                            execution_mode,
                            hwnd,
                            pid,
                            command,
                            stop_event,
                            mouse_position,
                        )
                        index += 1

                    if stop_event.is_set():
                        break

                    if mode == "once":
                        break

                    if mode == "interval":
                        interval = self._duration(repeat.get("interval", 30))

                        stop_event.wait(interval)

                    elif mode in ("loop", "timed"):
                        stop_event.wait(0.01)

            finally:
                if timer:
                    timer.cancel()

            status = "已停止" if stop_event.is_set() else "執行完成"

            self.log(f"{name}：{status}")

        except Exception as error:
            self.log(f"{name}：執行失敗 - {error}")

    def _duration(self, value):
        value = float(value)

        if not math.isfinite(value) or value < 0:
            raise ValueError("時間必須為非負有限數值")

        return value

    def _execute_command(
        self,
        input_handler,
        execution_mode,
        hwnd,
        pid,
        command,
        stop_event,
        mouse_position,
    ):
        command_type = command["type"]

        if command_type == "key":
            action = command.get("action")

            if action is None:
                # 舊版巨集相容
                action = "tap"
                duration = self._duration(command.get("hold_ms", 120)) / 1000
            else:
                duration = self._duration(command.get("duration", 0))

            if action == "tap":
                self._press_key(
                    input_handler, execution_mode, hwnd, pid, command["key"]
                )

                try:
                    stop_event.wait(duration)
                finally:
                    self._release_key(
                        input_handler, execution_mode, hwnd, pid, command["key"]
                    )

            elif action == "down":
                self._press_key(
                    input_handler, execution_mode, hwnd, pid, command["key"]
                )

                stop_event.wait(duration)

            elif action == "up":
                self._release_key(
                    input_handler, execution_mode, hwnd, pid, command["key"]
                )

            else:
                raise ValueError(f"未知的鍵盤操作：{action}")

        elif command_type in ("mouse", "click", "move"):
            if command_type == "move":
                action = "move"
                duration = 0

            elif command_type == "click" and "action" not in command:
                # 舊版巨集相容
                action = "tap"
                duration = 0.05

            else:
                action = command.get("action", "tap")
                duration = self._duration(command.get("duration", 0))

            if action == "current_click":
                if execution_mode != "foreground":
                    raise ValueError("點擊目前位置僅支援前景執行模式")

                input_handler.click_current_position()
                return

            if action == "up" and command_type == "mouse":
                x = mouse_position["x"]
                y = mouse_position["y"]

                if x is None or y is None:
                    raise ValueError("滑鼠彈起前沒有可用的滑鼠座標")

            else:
                x = int(command["x"])
                y = int(command["y"])

            if action != "up":
                mouse_position["x"] = x
                mouse_position["y"] = y

            if action == "tap":
                self._press_mouse(input_handler, execution_mode, hwnd, pid, x, y)

                try:
                    stop_event.wait(duration)
                finally:
                    self._release_mouse(input_handler, execution_mode, hwnd, pid, x, y)

            elif action == "down":
                self._press_mouse(input_handler, execution_mode, hwnd, pid, x, y)

            elif action == "up":
                stop_event.wait(0.01)

                self._release_mouse(input_handler, execution_mode, hwnd, pid, x, y)

            elif action == "move":
                if execution_mode == "background":
                    input_handler.move_mouse(hwnd, pid, x, y)
                else:
                    input_handler.move_mouse(x, y)

            else:
                raise ValueError(f"未知的滑鼠操作：{action}")

        elif command_type == "wait":
            stop_event.wait(self._duration(command["seconds"]))

        else:
            raise ValueError(f"未知的指令類型：{command_type}")

    def _press_key(self, handler, mode, hwnd, pid, key):
        if mode == "background":
            handler.press_key(hwnd, pid, key)
        else:
            handler.press_key(key)

    def _release_key(self, handler, mode, hwnd, pid, key):
        if mode == "background":
            handler.release_key(hwnd, pid, key)
        else:
            handler.release_key(key)

    def _press_mouse(self, handler, mode, hwnd, pid, x, y):
        if mode == "background":
            handler.press_mouse(hwnd, pid, x, y)
        else:
            handler.press_mouse(x, y)

    def _release_mouse(self, handler, mode, hwnd, pid, x, y):
        if mode == "background":
            handler.release_mouse(hwnd, pid, x, y)
        else:
            handler.release_mouse(x, y)

    def stop_macro(self, path):
        path = Path(path).resolve()

        with self.lock:
            task = self.tasks.get(path)

            if task is None:
                return False

            task["stop_event"].set()

            return True

    def stop(self):
        with self.lock:
            if not self.tasks:
                return

            self.log("正在停止所有巨集...")

            for task in self.tasks.values():
                task["stop_event"].set()

    def is_macro_running(self, path):
        path = Path(path).resolve()

        with self.lock:
            return path in self.tasks

    def get_running_paths(self):
        with self.lock:
            return set(self.tasks)

    def is_running(self):
        with self.lock:
            return bool(self.tasks)
