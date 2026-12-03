from pathlib import Path
from tkinter import ttk
from tkinter import font as tkfont


class MacroTreeMixin:
    def refresh_tree(self, select=None):
        opened = {iid: self.tree.item(iid, "open") for iid in self.tree.get_children()}

        self.tree.delete(*self.tree.get_children())

        for folder in self.manager.get_folders():
            state = self.manager.get_folder_state(folder)

            symbol = {"checked": "☑", "unchecked": "☐", "partial": "▣"}[state]

            self.tree.insert(
                "",
                "end",
                iid=str(folder),
                text=f"✎  📁 {folder.name}",
                values=("", "", symbol, "🗑"),
                open=opened.get(str(folder), True),
            )

            for path in self.manager.get_macros(folder):
                self.insert_macro(path, str(folder))

        for path in self.manager.get_macros():
            self.insert_macro(path, "")

        target = select or self.selected_path

        if target and self.tree.exists(str(target)):
            self.tree.selection_set(str(target))
            self.tree.see(str(target))

    def insert_macro(self, path, parent):
        data = self.manager.load_macro(path)

        enabled = data.get("enabled", False)

        symbol = "☑" if enabled else "☐"

        self.tree.insert(
            parent,
            "end",
            iid=str(path),
            text=f'✎  {data["name"]}',
            values=(data["hotkey"] or "—", "", symbol, "🗑"),
        )

    def on_tree_select(self, event=None):
        selection = self.tree.selection()

        if not selection:
            self.clear_selection()
            return

        path = Path(selection[0])
        self.selected_path = path

        if path.is_dir():
            self.current_path = None
            self.current_data = None
            self.title_var.set(path.name)
            self.window_var.set("")
            self.refresh_commands()
            self.update_status()
            self.update_editor_visibility()
            return

        self.load_macro(path)

    def can_toggle_enabled(self, path):
        if path.is_dir():
            return not any(
                self.runner.is_macro_running(child)
                for child in self.manager.get_macros(path)
            )

        return not self.runner.is_macro_running(path)

    def toggle_enabled(self, path):
        if not self.can_toggle_enabled(path):
            return

        if path.is_dir():
            state = self.manager.get_folder_state(path)

            self.manager.set_folder_enabled(path, state != "checked")
        else:
            data = self.manager.load(path)

            self.manager.set_enabled(path, not data.get("enabled", False))

        if self.current_path:
            self.current_data["enabled"] = self.manager.load(self.current_path).get(
                "enabled", False
            )

        self.refresh_tree()
        self.register_hotkey()

    def on_tree_click(self, event):
        iid = self.tree.identify_row(event.y)
        column = self.tree.identify_column(event.x)
        region = self.tree.identify_region(event.x, event.y)

        if region == "nothing" and not iid:
            self.root.focus_set()

            self.tree.selection_remove(*self.tree.selection())

            self.tree.focus("")
            self.clear_selection()

            return "break"

        if self.runner.is_running():
            if column == "#0":
                return

            if column != "#2":
                return "break"

        if not iid:
            return

        path = Path(iid)

        if column == "#1":
            if path.is_file() and self.is_hotkey_click(iid, event.x):
                self.tree.selection_set(iid)
                self.tree.focus(iid)

                self.configure_macro_hotkey(path)

                return "break"

            return

        if column == "#2":
            self.tree.selection_set(iid)
            self.tree.focus("")
            self.root.focus_set()
            return "break"

        if column == "#3":
            self.delete_item(path)
            return "break"

        if column == "#0":
            rename_click = self.is_rename_click(iid, event.x)

            if rename_click:
                self.rename_item(path)
                return "break"

        if column == "#0":
            element = self.tree.identify_element(event.x, event.y)

            if element.endswith("indicator"):
                return

            self.drag_path = path
            self.drag_start = (event.x, event.y)

    def is_hotkey_click(self, iid, mouse_x):
        bounds = self.tree.bbox(iid, "hotkey")

        if not bounds:
            return False

        x, y, width, height = bounds

        font_name = ttk.Style().lookup("Treeview", "font") or "TkDefaultFont"

        font = tkfont.Font(font=font_name)

        text = self.tree.set(iid, "hotkey")
        text_width = font.measure(text)

        center = x + width / 2
        half_width = text_width / 2 + 4

        return center - half_width <= mouse_x <= center + half_width

    def is_rename_click(self, iid, mouse_x):
        bounds = self.tree.bbox(iid, "#0")

        if not bounds:
            return False

        x, y, width, height = bounds

        font_name = ttk.Style().lookup("Treeview", "font") or "TkDefaultFont"

        font = tkfont.Font(font=font_name)
        center_y = y + height // 2

        for position in range(x, x + width):
            element = self.tree.identify_element(position, center_y)

            if element.endswith("text"):
                pencil_width = font.measure("✎")

                return position <= mouse_x <= position + pencil_width + 4

        return False
    pass
