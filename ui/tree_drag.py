import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

from services.macro_manager import MACROS_DIR


class TreeDragMixin:
    def create_drag_preview(self, text):
        preview = tk.Toplevel(self.root)

        preview.overrideredirect(True)
        preview.attributes("-topmost", True)
        preview.attributes("-alpha", 0.85)

        ttk.Label(
            preview, text=text, padding=(12, 8), relief="solid", borderwidth=1
        ).pack()

        return preview

    def move_drag_preview(self, preview, event):
        preview.geometry(f"+{event.x_root + 15}" f"+{event.y_root + 15}")

    def clear_tree_drag(self):
        if self.drag_preview is not None:
            self.drag_preview.destroy()
            self.drag_preview = None

        if self.drag_target:
            if self.tree.exists(self.drag_target):
                self.tree.item(self.drag_target, tags=())

        self.drag_target = None
        self.drag_path = None
        self.drag_start = None

        self.tree.configure(cursor="")

    def on_tree_drag(self, event):
        if not self.drag_path or not self.drag_start:
            return

        if self.runner.is_running():
            self.clear_tree_drag()
            return

        distance = abs(event.x - self.drag_start[0]) + abs(event.y - self.drag_start[1])

        if distance < 8 and self.drag_preview is None:
            return

        if self.drag_preview is None:
            path = self.drag_path

            text = f"📁 {path.name}" if path.is_dir() else path.stem

            self.drag_preview = self.create_drag_preview(text)

            self.tree.configure(cursor="fleur")

        self.move_drag_preview(self.drag_preview, event)

        if self.drag_target:
            if self.tree.exists(self.drag_target):
                self.tree.item(self.drag_target, tags=())

        self.drag_target = None

        if self.drag_path.is_dir():
            return

        iid = self.tree.identify_row(event.y)

        if iid:
            target = Path(iid)

            if target.is_file():
                target = target.parent

            if target != MACROS_DIR:
                self.drag_target = str(target)

                if self.tree.exists(self.drag_target):
                    self.tree.item(self.drag_target, tags=("drop_target",))

    def on_tree_release(self, event):
        path = self.drag_path
        dragging = self.drag_preview is not None

        self.clear_tree_drag()

        if not path or not dragging:
            return

        if self.runner.is_running():
            return

        if not (
            0 <= event.x < self.tree.winfo_width()
            and 0 <= event.y < self.tree.winfo_height()
        ):
            return

        if path.is_dir():
            return

        iid = self.tree.identify_row(event.y)
        region = self.tree.identify_region(event.x, event.y)

        if iid:
            target = Path(iid)

            if target == path:
                return

            folder = target if target.is_dir() else target.parent

        else:
            region = self.tree.identify_region(event.x, event.y)

            if region != "nothing":
                return

            folder = MACROS_DIR

        if folder == path.parent:
            return

        try:
            destination = self.manager.move_macro(path, folder)

            self.selected_path = destination
            self.refresh_tree(destination)
            self.load_macro(destination)

        except Exception as error:
            messagebox.showerror("移動失敗", str(error))
