import tkinter.font as tkfont
from tkinter import ttk, messagebox, simpledialog

from services.macro_manager import MACROS_DIR


class MacroActionsMixin:
    def create_folder(self):
        if self.runner.is_running():
            return

        name = simpledialog.askstring("新增資料夾", "資料夾名稱：", parent=self.root)

        if not name:
            return

        try:
            path = self.manager.create_folder(name)
            self.refresh_tree(path)
        except Exception as error:
            messagebox.showerror("新增失敗", str(error))

    def create_macro(self):
        if self.runner.is_running():
            return

        name = simpledialog.askstring("新增巨集", "巨集名稱：", parent=self.root)

        if not name:
            return

        folder = MACROS_DIR

        if self.selected_path:
            folder = (
                self.selected_path
                if self.selected_path.is_dir()
                else self.selected_path.parent
            )

        try:
            path = self.manager.create_macro(name, folder)

            self.refresh_tree(path)
            self.load_macro(path)

        except Exception as error:
            messagebox.showerror("新增失敗", str(error))

    def rename_item(self, path):
        if self.runner.is_running():
            return

        iid = str(path)
        bounds = self.tree.bbox(iid, "#0")

        if not bounds:
            return

        x, y, width, height = bounds

        is_folder = path.is_dir()

        old_name = path.name if is_folder else path.stem

        text_x = x
        center_y = y + height // 2

        for position in range(x, x + width):
            element = self.tree.identify_element(position, center_y)

            if element.endswith("text"):
                text_x = position
                break

        font_name = ttk.Style().lookup("Treeview", "font") or "TkDefaultFont"

        font = tkfont.Font(font=font_name)

        prefix = "✎  📁 " if is_folder else "✎  "

        text_x += font.measure(prefix)

        was_open = self.tree.item(iid, "open")

        entry = ttk.Entry(self.tree)

        entry.insert(0, old_name)

        entry.place(x=text_x, y=y, width=max(1, x + width - text_x), height=height)

        finished = False

        def finish(save):
            nonlocal finished

            if finished:
                return "break"

            finished = True

            name = entry.get().strip()
            entry.destroy()

            if not save or not name or name == old_name or self.runner.is_running():
                return "break"

            try:
                if is_folder:
                    destination = self.manager.rename_folder(path, name)
                else:
                    destination = self.manager.rename_macro(path, name)

                self.current_path = None
                self.current_data = None
                self.selected_path = destination

                self.refresh_tree(destination)

                if is_folder:
                    self.tree.item(str(destination), open=was_open)

                self.on_tree_select()

            except Exception as error:
                messagebox.showerror("改名失敗", str(error))

            return "break"

        entry.bind("<Return>", lambda event: finish(True))

        entry.bind("<Escape>", lambda event: finish(False))

        entry.bind("<FocusOut>", lambda event: finish(True))

        entry.focus_set()
        entry.select_range(0, tk.END)

    def delete_item(self, path):
        if self.runner.is_running():
            return

        if path.is_dir():
            count = len(self.manager.get_macros(path))

            message = (
                f"確定刪除「{path.name}」資料夾？\n\n"
                f"只會刪除資料夾本身，"
                f"其中 {count} 份巨集將保留"
                f"並移至根目錄。"
            )
        else:
            message = f"確定永久刪除「{path.stem}」？"

        if not messagebox.askyesno("確認刪除", message):
            return

        try:
            if path.is_dir():
                self.manager.delete_folder(path)
            else:
                self.manager.delete_macro(path)

            self.clear_selection()
            self.refresh_tree()
            self.register_hotkey()

        except Exception as error:
            messagebox.showerror("刪除失敗", str(error))
