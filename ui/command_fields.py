import ctypes
import math
import tkinter as tk
from tkinter import ttk

from core.bg_input import KEY_MAP


class CommandFieldsMixin:
    def create_note_field(self, parent, command):
        variable = tk.StringVar(value=command.get("note", ""))

        entry = ttk.Entry(parent, textvariable=variable, style="Note.TEntry", width=8)

        placeholder = ttk.Label(
            entry,
            text="備註",
            foreground=self.colors["muted"],
            background=ttk.Style().lookup("TEntry", "fieldbackground"),
        )

        def update_placeholder(event=None):
            if not variable.get() and entry.focus_get() != entry:
                placeholder.place(x=5, rely=0.5, anchor="w")
            else:
                placeholder.place_forget()

        def save_note(*args):
            command["note"] = variable.get()
            self.save_current()
            update_placeholder()

        def focus_entry(event=None):
            entry.focus_set()
            placeholder.place_forget()

        placeholder.bind("<Button-1>", focus_entry)

        entry.bind("<FocusIn>", update_placeholder)
        entry.bind("<FocusOut>", update_placeholder)

        variable.trace_add("write", save_note)

        update_placeholder()

        return entry

    def create_key_field(self, parent, command):
        def save_key(key):
            command["key"] = key
            self.save_current()

        entry = self.create_key_capture(parent, command.get("key", ""), save_key)

        entry.configure(width=4, style="Command.TEntry")

        entry.pack(side=tk.LEFT, padx=5)

    def create_key_capture(self, parent, initial_value, on_change):
        variable = tk.StringVar(value=initial_value)

        entry = ttk.Entry(
            parent, textvariable=variable, width=20, justify="center", state="readonly"
        )

        vk_map = {vk: key for key, vk in KEY_MAP.items()}

        vk_map[0x1B] = "ESC"

        vk_map.update({vk: chr(vk) for vk in range(0x41, 0x5B)})

        vk_map.update({vk: chr(vk) for vk in range(0x30, 0x3A)})

        get_key_state = ctypes.windll.user32.GetAsyncKeyState
        get_key_state.argtypes = [ctypes.c_int]
        get_key_state.restype = ctypes.c_short

        previous = set()
        captured = set()
        timer = None

        modifier_order = (0x11, 0x10, 0x12)

        def read_pressed():
            return {vk for vk in vk_map if get_key_state(vk) & 0x8000}

        def poll_keys():
            nonlocal previous, timer

            timer = None

            if not entry.winfo_exists():
                return

            if entry.focus_get() != entry:
                return

            current = read_pressed()
            new_keys = current - previous

            if not self.runner.is_running():
                if new_keys:
                    if not previous:
                        captured.clear()

                    captured.update(current)

                    ordered = [vk for vk in modifier_order if vk in captured]

                    ordered.extend(sorted(captured - set(modifier_order)))

                    key = "+".join(vk_map[vk] for vk in ordered)

                    variable.set(key)
                    on_change(key)

                if not current:
                    captured.clear()

            previous = current

            timer = entry.after(15, poll_keys)

        def start_capture(event=None):
            nonlocal previous, timer

            if timer is not None:
                return

            previous = read_pressed()
            captured.clear()
            timer = entry.after(15, poll_keys)

        def stop_capture(event=None):
            nonlocal timer

            if timer is not None:
                entry.after_cancel(timer)
                timer = None

        entry.bind("<FocusIn>", start_capture)
        entry.bind("<FocusOut>", stop_capture)
        entry.bind("<Destroy>", stop_capture)

        entry.bind("<KeyPress>", lambda event: "break")

        entry.bind("<Button-1>", lambda event: entry.focus_set())

        return entry

    def create_number_field(
        self, parent, command, key, label, unit="", integer=False, scale=1, width=4
    ):
        if label:
            ttk.Label(parent, text=label).pack(side=tk.LEFT)

        def display_value():
            value = command.get(key, 0) * scale
            return f"{value:g}"

        variable = tk.StringVar(value=display_value())

        entry = ttk.Entry(
            parent,
            textvariable=variable,
            width=width,
            style="Command.TEntry",
            justify="center",
        )

        entry.pack(side=tk.LEFT, padx=3)

        if unit:
            ttk.Label(parent, text=unit).pack(side=tk.LEFT, padx=(0, 3))

        def save_value(*args):
            if self.runner.is_running():
                return

            try:
                value = int(variable.get()) if integer else float(variable.get())

                if value < 0 or not math.isfinite(value):
                    return

            except ValueError:
                return

            command[key] = value if scale == 1 else value / scale

            self.save_current()

        def restore_value(event=None):
            variable.set(display_value())

        variable.trace_add("write", save_value)

        entry.bind("<FocusOut>", restore_value)
        entry.bind("<Return>", restore_value)

        return variable

    def create_action_field(self, parent, command, default_action="tap"):
        options = {
            "按下彈起": "tap",
            "按下": "down",
            "彈起": "up",
        }

        if command["type"] in ("mouse", "click", "move"):
            options["移動"] = "move"

            if self.execution_mode_var.get() == "前景執行":
                options["點擊"] = "current_click"

        reverse_options = {value: label for label, value in options.items()}

        variable = tk.StringVar(
            value=reverse_options.get(command.get("action", default_action), "按下彈起")
        )

        combo = ttk.Combobox(
            parent,
            textvariable=variable,
            values=list(options),
            state="readonly",
            width=8,
        )
        combo.pack(side=tk.LEFT, padx=3)

        def update_action(event=None):
            if self.runner.is_running():
                return

            command["action"] = options[variable.get()]
            self.save_current()
            self.refresh_commands()

        combo.bind("<<ComboboxSelected>>", update_action)

        return variable
