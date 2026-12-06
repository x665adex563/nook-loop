import tkinter as tk


class MacroSettingsMixin:
    def on_mode_change(self, event=None):
        self.update_interval_state()
        self.save_settings()

    def update_interval_state(self):
        mode = self.mode_options[self.mode_var.get()]

        self.mode_label.pack_forget()
        self.interval_entry.pack_forget()
        self.seconds_label.pack_forget()
        self.stop_label.pack_forget()

        if mode in ("interval", "timed"):
            self.mode_label.config(text="執行" if mode == "timed" else "每輪結束後等待")

            self.mode_label.pack(side=tk.LEFT)

            self.interval_entry.pack(side=tk.LEFT, padx=5)
            self.seconds_label.pack(side=tk.LEFT)

            if mode == "timed":
                self.stop_label.pack(side=tk.LEFT)

            self.interval_entry.config(state="normal")

        else:
            self.interval_entry.config(state="disabled")

    def save_settings(self, event=None):
        if self.loading or not self.current_data:
            return

        if self.runner.is_running():
            return

        try:
            interval = float(self.interval_var.get().strip())

            if interval < 0:
                interval = 0

        except ValueError:
            interval = 0

        self.interval_var.set(str(int(interval) if interval.is_integer() else interval))

        self.current_data["execution_mode"] = (
            self.execution_mode_options[self.execution_mode_var.get()]
        )

        self.current_data["window_title"] = self.window_var.get()

        self.current_data["repeat"] = {
            "mode": self.mode_options[self.mode_var.get()],
            "interval": interval,
        }

        self.save_current()

    def save_current(self):
        if not self.current_path or not self.current_data:
            return

        latest = self.manager.load(self.current_path)

        self.current_data["enabled"] = latest.get("enabled", False)

        self.manager.save(self.current_path, self.current_data)

        self.saved_var.set("已自動儲存")

    def on_execution_mode_change(self, event=None):
        self.update_execution_mode_state()
        self.save_settings()

    def update_execution_mode_state(self):
        self.window_label.pack_forget()
        self.window_combo.pack_forget()

        if self.execution_mode_var.get() == "背景執行":
            self.window_label.pack(side=tk.LEFT, padx=(0, 5))
            self.window_combo.pack(
                side=tk.LEFT, fill=tk.X, expand=True
            )
