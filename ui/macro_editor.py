import tkinter as tk
from pathlib import Path


class MacroEditorMixin:
    def update_editor_visibility(self):
        self.title_row.pack_forget()
        self.editor_body.pack_forget()

        if self.selected_path is not None:
            self.title_row.pack(fill=tk.X, pady=(0, 10))

        if self.current_path is not None:
            self.editor_body.pack(fill=tk.BOTH, expand=True)

    def clear_selection(self):
        self.current_path = None
        self.current_data = None
        self.selected_path = None

        self.title_var.set("")
        self.execution_mode_var.set("背景執行")
        self.update_execution_mode_state()
        self.window_var.set("")
        self.mode_var.set("僅執行一次")
        self.interval_var.set("30")
        self.saved_var.set("")

        self.update_interval_state()
        self.refresh_commands()
        self.update_status()
        self.update_editor_visibility()

    def load_macro(self, path):
        self.loading = True

        try:
            self.current_path = Path(path)
            self.selected_path = Path(path)
            self.current_data = self.manager.load_macro(path)

            data = self.current_data
            repeat = data.get("repeat", {})

            self.title_var.set(data["name"])

            self.window_var.set(data.get("window_title", ""))

            execution_mode = data.get("execution_mode", "background")

            self.execution_mode_var.set(
                "前景執行"
                if execution_mode == "foreground"
                else "背景執行"
            )

            self.update_execution_mode_state()

            mode = repeat.get("mode", "once")

            for label, value in self.mode_options.items():
                if value == mode:
                    self.mode_var.set(label)
                    break

            self.update_interval_state()

            self.interval_var.set(str(repeat.get("interval", 30)))

            self.refresh_commands()

        finally:
            self.loading = False
            self.update_editor_visibility()
