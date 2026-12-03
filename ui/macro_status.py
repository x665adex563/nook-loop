import tkinter as tk
from pathlib import Path
from tkinter import ttk


class MacroStatusMixin:
    def update_macro_status(self):
        if not self.current_path or not self.current_data:
            self.macro_start_button.config(
                text="執行",
                state="disabled",
                background=self.colors["green_disabled"],
                cursor="arrow",
            )

            self.macro_status_light.delete("all")

            self.macro_status_light.configure(cursor="")

            return

        macro = self.current_data

        running = self.runner.is_macro_running(self.current_path)

        enabled = macro.get("enabled", False)

        self.draw_status_light(
            self.macro_status_light,
            "running" if running else "enabled" if enabled else "idle",
        )

        self.macro_status_light.configure(cursor="" if running else "hand2")

        text = "停止" if running else "執行"

        self.macro_start_button.config(
            text=text,
            state="normal",
            background=self.colors["green"][0],
            cursor="hand2",
        )

    def update_tree_separators(self):
        self.tree_header_separator.configure(background=self.colors["separator"])

        for separator in self.tree_separators.values():
            separator.configure(background=self.colors["separator"])

        header_y = 0

        for y in range(self.tree.winfo_height()):
            region = self.tree.identify_region(10, y)

            if region == "heading":
                header_y = y

            elif header_y:
                break

        if header_y:
            self.tree_header_separator.place(
                x=1, y=header_y, width=self.tree.winfo_width() - 2, height=1
            )
        else:
            self.tree_header_separator.place_forget()

        visible = set()

        items = []

        for iid in self.tree.get_children():
            items.append(iid)
            items.extend(self.tree.get_children(iid))

        for iid in items:
            bounds = self.tree.bbox(iid)

            if not bounds:
                continue

            x, y, width, height = bounds

            line_y = y + height - 1

            if self.tree.identify_row(line_y) != iid:
                continue

            visible.add(iid)

            if iid not in self.tree_separators:
                self.tree_separators[iid] = tk.Frame(
                    self.tree,
                    background=self.colors["separator"],
                    height=1,
                    borderwidth=0,
                )

            self.tree_separators[iid].place(x=x, y=line_y, width=width, height=1)

        for iid in list(self.tree_separators):
            if iid not in visible:
                self.tree_separators.pop(iid).destroy()

    def update_tree_status(self):
        visible = set()

        for iid in self.tree.get_children():
            if self.update_item_status(iid):
                visible.add(iid)

            for child in self.tree.get_children(iid):
                if self.update_item_status(child):
                    visible.add(child)

        for iid in list(self.tree_status_lights):
            if iid not in visible:
                self.tree_status_lights.pop(iid).destroy()

        self.update_tree_separators()

    def on_macro_status_click(self, event):
        if not self.current_path or not self.current_data:
            return "break"

        return self.on_status_click(self.current_path)

    def on_status_click(self, path):
        if not self.can_toggle_enabled(path):
            return "break"

        self.root.focus_set()

        self.tree.selection_set(str(path))

        self.toggle_enabled(path)

        return "break"

    def scroll_tree_status(self, event):
        self.tree.yview_scroll(-int(event.delta / 120), "units")

        self.update_tree_status()

        return "break"

    def update_item_status(self, iid):
        bounds = self.tree.bbox(iid, "status")

        if not bounds:
            return False

        path = Path(iid)

        if path.is_dir():
            running = any(
                self.runner.is_macro_running(Path(child))
                for child in self.tree.get_children(iid)
            )

            enabled = self.tree.set(iid, "check") in ("☑", "▣")

        else:
            running = self.runner.is_macro_running(path)
            enabled = self.tree.set(iid, "check") == "☑"

        status = "running" if running else "enabled" if enabled else "idle"

        x, y, width, height = bounds

        center_x = x + width // 2
        center_y = y + height // 2

        if self.tree.identify_row(center_y) != iid:
            return False

        if iid not in self.tree_status_lights:
            canvas = self.create_status_light(self.tree)

            canvas.bind("<Button-1>", lambda event: self.on_status_click(path))

            canvas.bind("<MouseWheel>", self.scroll_tree_status)

            self.tree_status_lights[iid] = canvas

        canvas = self.tree_status_lights[iid]

        style = ttk.Style()

        background = style.lookup(
            "Treeview",
            "background",
            ("selected",) if iid in self.tree.selection() else (),
        )

        if "drop_target" in self.tree.item(iid, "tags"):
            background = self.colors["drop_target"]

        canvas.configure(
            background=background or "#FFFFFF", cursor="" if running else "hand2"
        )

        self.draw_status_light(canvas, status)

        canvas.place(x=center_x - 9, y=center_y - 9)

        return True

    def update_status(self):
        self.update_macro_status()
        self.update_tree_status()
