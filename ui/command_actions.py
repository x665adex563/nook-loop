from tkinter import messagebox

from core.window_manager import find_window
from ui.coordinate_picker import pick_coordinate, pick_screen_coordinate


class CommandActionsMixin:
    def add_command(self):
        if not self.current_data:
            return

        if self.runner.is_running():
            return

        defaults = {
            "鍵盤輸入": {
                "type": "key",
                "key": "",
                "action": "tap",
                "duration": 0,
            },
            "滑鼠點擊": {
                "type": "click",
                "x": 0,
                "y": 0,
                "action": "tap",
                "duration": 0,
            },
            "等待": {"type": "wait", "seconds": 1},
            "滑鼠移動": {"type": "move", "x": 0, "y": 0},
            "範圍重複執行": {"type": "repeat_range", "count": 5},
        }

        command = defaults[self.kind_var.get()]

        command["note"] = ""

        self.current_data["commands"].append(command)

        self.save_current()
        self.refresh_commands()

        self.root.update_idletasks()
        self.command_canvas.yview_moveto(1)

    def delete_command(self, index):
        if self.runner.is_running():
            return

        if not self.current_data:
            return

        commands = self.current_data["commands"]

        for i, command in enumerate(commands):
            if command["type"] != "repeat_range" or i == index:
                continue

            count = command.get("range_count", 0)

            if i < index <= i + count:
                command["range_count"] = max(0, count - 1)

        commands.pop(index)

        self.save_current()
        self.refresh_commands()

    def capture_position(self, command, x_var, y_var):
        if self.runner.is_running():
            return

        def receive(x, y):
            command["x"] = x
            command["y"] = y

            x_var.set(str(x))
            y_var.set(str(y))

            self.save_current()

        try:
            if self.execution_mode_var.get() == "前景執行":
                pick_screen_coordinate(self.root, receive)

            else:
                window = find_window(self.window_var.get())

                if not window:
                    messagebox.showerror("擷取失敗", "找不到唯一的目標視窗")
                    return

                pick_coordinate(self.root, window["hwnd"], receive)

        except Exception as error:
            messagebox.showerror("擷取失敗", str(error))
