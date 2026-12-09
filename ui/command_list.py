import tkinter as tk
from tkinter import ttk


class CommandListMixin:
    def update_command_scrollbar(self, event=None):
        self.root.after_idle(self._refresh_command_scrollbar)

    def _refresh_command_scrollbar(self):
        bbox = self.command_canvas.bbox("all")

        if not bbox:
            self.command_scrollbar.pack_forget()
            self.command_canvas.configure(scrollregion=(0, 0, 0, 0))
            return

        self.command_canvas.configure(scrollregion=bbox)

        content_height = self.commands.winfo_reqheight()
        canvas_height = self.command_canvas.winfo_height()

        if content_height > canvas_height:
            if not self.command_scrollbar.winfo_ismapped():
                self.command_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        else:
            self.command_scrollbar.pack_forget()
            self.command_canvas.yview_moveto(0)

    def scroll_commands(self, event):
        widget = self.root.winfo_containing(event.x_root, event.y_root)

        while widget is not None:
            if widget == self.command_canvas:
                if not self.command_scrollbar.winfo_ismapped():
                    return "break"

                self.command_canvas.yview_scroll(-int(event.delta / 120), "units")
                return "break"

            widget = getattr(widget, "master", None)

    def command_rows(self):
        return [
            widget
            for widget in self.commands.pack_slaves()
            if getattr(widget, "is_command_row", False)
        ]

    def refresh_commands(self):
        for widget in self.commands.winfo_children():
            widget.destroy()

        if not self.current_data:
            return

        commands = self.current_data["commands"]
        rows = []
        range_handles = []

        for index, command in enumerate(commands):
            row = self.create_command_row(index, command)
            rows.append(row)

        for index, command in enumerate(commands):
            if command["type"] != "repeat_range":
                continue

            count = max(0, command.get("range_count", 0))

            handle = tk.Frame(
                self.commands,
                background=ttk.Style().lookup("TFrame", "background"),
                padx=0,
                pady=0,
            )

            handle.label = ttk.Label(
                handle,
                text=f"↑  ⠿  拖曳設定範圍  ·  {count} 列  ↑",
                style="RangeHandle.TLabel",
                cursor="sizing",
                anchor="center",
            )
            handle.label.pack(fill=tk.X)

            handle.is_range_handle = True
            handle.range_command_index = index
            handle.range_controller_row = rows[index]

            handle.label.bind("<ButtonPress-1>", self.start_range_drag)
            self.root.bind_all("<B1-Motion>", self.drag_range)
            handle.label.bind("<ButtonRelease-1>", self.finish_range_drag)

            handle.pack(fill=tk.X, pady=1)

            range_handles.append((index, count, handle))

        for index, count, handle in range_handles:
            target = min(index + count, len(rows) - 1)

            if rows:
                handle.pack_configure(after=rows[target])

        self.draw_saved_range_markers()
        self.root.after_idle(self.align_command_fields)

    def draw_saved_range_markers(self):
        commands = self.current_data["commands"]
        rows = self.command_rows()

        for index, command in enumerate(commands):
            if command["type"] != "repeat_range":
                continue

            count = command.get("range_count", 0)

            for row in rows[index + 1 : index + 1 + count]:
                marker = tk.Frame(
                    row,
                    background="#4A90D9",
                    width=4,
                    borderwidth=0,
                )
                marker.range_controller_index = index
                marker.place(x=0, y=0, relheight=1)

    def create_command_row(self, index, command):
        frame_bg = ttk.Style().lookup("TFrame", "background")

        row = tk.Frame(
            self.commands,
            background=frame_bg,
            padx=5,
            pady=4,
            highlightthickness=0,
            highlightbackground="#6AA9FF",
            highlightcolor="#6AA9FF",
        )
        row.is_command_row = True
        row.command_index = index
        row.pack(fill=tk.X, pady=1)

        tk.Frame(
            row,
            background=self.colors["separator"],
            height=1,
            borderwidth=0,
            highlightthickness=0,
        ).pack(side=tk.BOTTOM, fill=tk.X, pady=(5, 0))

        handle = ttk.Label(
            row,
            text="⠿",
            style="CommandMuted.TLabel",
            cursor="fleur",
            width=3,
            anchor="center",
        )
        handle.pack(side=tk.LEFT)
        handle.bind(
            "<ButtonPress-1>", lambda event: self.start_command_drag(event, index, row)
        )
        handle.bind("<B1-Motion>", self.drag_command)
        handle.bind("<ButtonRelease-1>", self.finish_command_drag)

        labels = {
            "key": "鍵盤",
            "mouse": "滑鼠",
            "click": "滑鼠",
            "move": "滑鼠",
            "wait": "等待",
            "repeat_range": "範圍重複執行",
        }
        row.number_label = ttk.Label(
            row,
            text=f"{index + 1}. {labels[command['type']]}",
            width=13,
        )
        row.number_label.pack(side=tk.LEFT)

        ttk.Button(
            row,
            text="×",
            width=3,
            style="CommandDelete.TButton",
            cursor="hand2",
            command=lambda: self.delete_command(index),
        ).pack(side=tk.RIGHT, padx=1)

        content = ttk.Frame(row)
        content.pack(side=tk.LEFT, fill=tk.X, expand=True)
        content.columnconfigure(1, weight=1)
        fields = ttk.Frame(content)
        fields.grid(row=0, column=0, sticky="w")

        if command["type"] == "key":
            self.create_action_field(fields, command)
            self.create_key_field(fields, command)

            if command.get("action", "tap") == "tap":
                self.create_number_field(
                    fields, command, "duration", "", "毫秒", scale=1000
                )

        elif command["type"] in ("mouse", "click", "move"):
            default_action = {
                "click": "tap",
                "move": "move",
            }.get(command["type"], "tap")

            action = command.get("action", default_action)

            self.create_action_field(fields, command, default_action)

            if action not in ("up", "current_click"):
                x_var = self.create_number_field(
                    fields, command, "x", "X", integer=True
                )
                y_var = self.create_number_field(
                    fields, command, "y", "Y", integer=True
                )

                capture_button = ttk.Button(
                    fields,
                    text="⊙",
                    width=3,
                    command=lambda: self.capture_position(command, x_var, y_var),
                )
                capture_button.pack(side=tk.LEFT, padx=3)

                self.add_tooltip(capture_button, "擷取位置")

            if action == "tap":
                default_duration = (
                    0.05
                    if command["type"] == "click" and "action" not in command
                    else 0
                )
                command.setdefault("duration", default_duration)

                self.create_number_field(
                    fields, command, "duration", "", "毫秒", scale=1000
                )

        elif command["type"] == "wait":
            self.create_number_field(fields, command, "seconds", "", "毫秒", scale=1000)

        elif command["type"] == "repeat_range":
            self.create_number_field(fields, command, "count", "重複", integer=True)
            ttk.Label(fields, text="次").pack(side=tk.LEFT)

        self.create_note_field(content, command).grid(
            row=0, column=1, sticky="ew", padx=(8, 5)
        )
        return row

    def align_command_fields(self):
        self.root.update_idletasks()

        contents = []

        for row in self.commands.winfo_children():
            for widget in row.winfo_children():
                if isinstance(widget, ttk.Frame):
                    fields = widget.grid_slaves(row=0, column=0)

                    if fields:
                        contents.append((widget, fields[0]))

        if not contents:
            return

        width = max(fields.winfo_reqwidth() for content, fields in contents)

        for content, fields in contents:
            content.columnconfigure(0, minsize=width)
