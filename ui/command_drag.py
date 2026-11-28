import tkinter as tk
from tkinter import ttk


class CommandDragMixin:
    def start_command_drag(self, event, index, row):
        if self.runner.is_running():
            return

        if not self.current_data:
            return

        self.root.focus_set()

        ttk.Style().configure(
            "RangeDragHighlight.TLabel",
            background="#2B3038",
            relief="solid",
            borderwidth=2,
        )

        group = [row]
        handle = None

        if self.current_data["commands"][index]["type"] == "repeat_range":
            widgets = self.commands.pack_slaves()

            handle = next(
                (
                    widget
                    for widget in widgets
                    if getattr(widget, "is_range_handle", False)
                    and widget.range_controller_row == row
                ),
                None,
            )

            if handle is not None:
                start = widgets.index(row)
                end = widgets.index(handle)
                group = widgets[start : end + 1]

        self.command_drag = {
            "index": index,
            "target": index,
            "row": row,
            "group": group,
            "range_counts": {
                command_index: command.get("range_count", 0)
                for command_index, command in enumerate(self.current_data["commands"])
                if command["type"] == "repeat_range"
            },
        }

        for command_row in group:
            if getattr(command_row, "is_command_row", False):
                command_row.configure(
                    highlightthickness=2,
                    highlightbackground="#4A90D9",
                    highlightcolor="#4A90D9",
                )

        if handle is not None:
            handle.configure(
                background="#4A90D9",
                padx=2,
                pady=2,
            )

    def drag_command(self, event):
        if self.command_drag is None:
            return

        drag = self.command_drag
        row = drag["row"]

        group = drag["group"]

        widgets = [
            widget
            for widget in self.commands.pack_slaves()
            if widget not in group
        ]

        insertion = len(widgets)

        for index, widget in enumerate(widgets):
            middle = widget.winfo_rooty() + widget.winfo_height() / 2

            if event.y_root < middle:
                insertion = index
                break

        anchor = widgets[insertion] if insertion < len(widgets) else None

        if anchor:
            for widget in group:
                widget.pack_configure(before=anchor)
        elif widgets:
            previous = widgets[-1]

            for widget in group:
                widget.pack_configure(after=previous)
                previous = widget
        else:
            for widget in group:
                widget.pack_configure()

        target = sum(
            1
            for widget in widgets[:insertion]
            if getattr(widget, "is_command_row", False)
        )

        drag["target"] = target

        self.root.update_idletasks()

        # Update command numbers.
        for index, command_row in enumerate(self.command_rows()):
            label_text = command_row.number_label.cget("text")
            command_name = label_text.split(". ", 1)[1]

            command_row.number_label.configure(text=f"{index + 1}. {command_name}")

        # Update range counts according to current widget order.
        widgets = self.commands.pack_slaves()

        for handle in widgets:
            if not getattr(handle, "is_range_handle", False):
                continue

            controller_row = handle.range_controller_row

            if controller_row not in widgets:
                continue

            start = widgets.index(controller_row)
            end = widgets.index(handle)

            if end <= start:
                count = 0
            else:
                count = sum(
                    1
                    for widget in widgets[start + 1 : end]
                    if getattr(widget, "is_command_row", False)
                )

            drag["range_counts"][handle.range_command_index] = count

            handle.label.configure(text=f"↑  ⠿  拖曳設定範圍  ·  {count} 列  ↑")

        # Remove existing range markers.
        for command_row in self.command_rows():
            for marker in command_row.winfo_children():
                if hasattr(marker, "range_controller_index"):
                    marker.destroy()

        # Redraw range markers according to current widget order.
        widgets = self.commands.pack_slaves()

        for handle in widgets:
            if not getattr(handle, "is_range_handle", False):
                continue

            controller_row = handle.range_controller_row

            if controller_row not in widgets:
                continue

            start = widgets.index(controller_row)
            end = widgets.index(handle)

            if end <= start:
                continue

            for widget in widgets[start + 1 : end]:
                if not getattr(widget, "is_command_row", False):
                    continue

                marker = tk.Frame(
                    widget,
                    background="#4A90D9",
                    width=4,
                    borderwidth=0,
                )

                marker.range_controller_index = handle.range_command_index
                marker.place(x=0, y=0, relheight=1)

        self.root.update_idletasks()

    def finish_command_drag(self, event):
        if self.command_drag is None:
            return

        drag = self.command_drag
        self.command_drag = None

        index = drag["index"]
        target = drag["target"]

        if self.runner.is_running() or not self.current_data:
            self.refresh_commands()
            return

        commands = self.current_data["commands"]

        for command_index, count in drag["range_counts"].items():
            commands[command_index]["range_count"] = count

        if index != target:
            group_size = sum(
                1 for widget in drag["group"] if getattr(widget, "is_command_row", False)
            )

            group_commands = commands[index : index + group_size]

            del commands[index : index + len(group_commands)]
            commands[target:target] = group_commands

        self.save_current()
        self.refresh_commands()
