import tkinter as tk
from tkinter import ttk
from datetime import datetime


class LogMixin:
    def build_log(self):
        self.log_frame = ttk.Frame(self.root)

        self.log_visible = False

        self.log_text = tk.Text(
            self.log_frame, height=7, state="disabled", font=("Consolas", 10)
        )

        self.light_log_colors = {
            option: self.log_text.cget(option)
            for option in (
                "background",
                "foreground",
                "insertbackground",
                "selectbackground",
                "selectforeground",
                "highlightbackground",
                "highlightcolor",
            )
        }

        self.log_text.pack(fill=tk.BOTH, expand=True)

    def toggle_log(self):
        self.log_visible = not self.log_visible

        if self.log_visible:
            self.log_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        else:
            self.log_frame.pack_forget()

    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")

        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")
