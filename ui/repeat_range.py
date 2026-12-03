import tkinter as tk


class RepeatRangeMixin:
    def start_range_drag(self, event):
        if self.runner.is_running() or not self.current_data:
            return

        handle = event.widget.master
        index = handle.range_command_index
        rows = self.command_rows()

        if index >= len(rows) - 1:
            return

        self.range_drag = {
            "index": index,
            "count": max(0, self.current_data["commands"][index].get("range_count", 0)),
            "markers": [],
            "handle": handle,
        }
        for row in rows[index + 1 : index + 1 + self.range_drag["count"]]:
            for marker in row.winfo_children():
                if getattr(marker, "range_controller_index", None) == index:
                    marker.destroy()
        self.update_range_highlights()

    def drag_range(self, event):
        if self.range_drag is None:
            return

        rows = self.command_rows()
        index = self.range_drag["index"]
        count = 0

        for row in rows[index + 1 :]:
            middle = row.winfo_rooty() + row.winfo_height() / 2
            if event.y_root >= middle:
                count += 1

        count = max(0, min(count, len(rows) - index - 1))
        self.range_drag["count"] = count
        self.range_drag["handle"].label.configure(
            text=f"↑  ⠿  拖曳設定範圍  ·  {count} 列  ↑"
        )
        self.update_range_highlights()

    def update_range_highlights(self):
        if self.range_drag is None:
            return

        self.clear_range_highlights()
        rows = self.command_rows()
        index = self.range_drag["index"]
        count = self.range_drag["count"]

        for row in rows[index + 1 : index + 1 + count]:
            markers = [
                tk.Frame(row, background="#4A90D9", height=3),
                tk.Frame(row, background="#4A90D9", height=3),
                tk.Frame(row, background="#4A90D9", width=3),
                tk.Frame(row, background="#4A90D9", width=3),
            ]

            markers[0].place(x=0, y=0, relwidth=1)
            markers[1].place(x=0, rely=1, relwidth=1, anchor="sw")
            markers[2].place(x=0, y=0, relheight=1)
            markers[3].place(relx=1, y=0, relheight=1, anchor="ne")

            self.range_drag["markers"].extend(markers)

        # Move the independent insertion row immediately below the current range.
        handle = self.range_drag["handle"]
        target = min(index + count, len(rows) - 1)
        if rows:
            handle.pack_configure(after=rows[target])

        self.root.update_idletasks()

    def clear_range_highlights(self):
        if self.range_drag is None:
            return

        for marker in self.range_drag.get("markers", []):
            marker.destroy()

        self.range_drag["markers"] = []

    def finish_range_drag(self, event):
        if self.range_drag is None:
            return

        drag = self.range_drag

        self.clear_range_highlights()

        if self.runner.is_running() or not self.current_data:
            self.range_drag = None
            return

        index = drag["index"]
        count = drag["count"]

        command = self.current_data["commands"][index]
        command["range_count"] = count

        self.range_drag = None

        self.save_current()
        self.refresh_commands()
