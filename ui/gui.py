import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from tkinter import font as tkfont
from pathlib import Path
from queue import Queue, Empty
from datetime import datetime

from core.window_manager import get_windows, find_window
from core.hotkey_manager import HotkeyManager
from core.bg_input import KEY_MAP
from services.macro_manager import MacroManager, MACROS_DIR
from services.macro_runner import MacroRunner
from ui.coordinate_picker import pick_coordinate
from ui.theme import THEMES, apply_ttk_theme, apply_titlebar_theme
from PIL import Image, ImageDraw, ImageGrab, ImageTk
from ui.command_fields import CommandFieldsMixin
from ui.macro_settings import MacroSettingsMixin
from ui.command_list import CommandListMixin
from ui.command_actions import CommandActionsMixin
from ui.command_drag import CommandDragMixin
from ui.repeat_range import RepeatRangeMixin
from ui.macro_status import MacroStatusMixin
from ui.hotkey_ui import HotkeyUIMixin
from ui.macro_tree import MacroTreeMixin
from ui.appearance import AppearanceMixin

class App(
    CommandFieldsMixin,
    MacroSettingsMixin,
    CommandListMixin,
    CommandActionsMixin,
    CommandDragMixin,
    RepeatRangeMixin,
    MacroStatusMixin,
    HotkeyUIMixin,
    MacroTreeMixin,
    AppearanceMixin,
):
    def __init__(self, root):
        self.root = root

        self.root.title("Nook Loop")
        self.root.iconbitmap(
            str(Path(__file__).resolve().parent.parent / "assets" / "icon.ico")
        )
        self.root.geometry("1050x720")
        self.root.minsize(850, 550)

        self.manager = MacroManager()
        self.events = Queue()

        self.runner = MacroRunner(
            log_callback=lambda message: self.events.put(("log", message))
        )

        self.hotkey = HotkeyManager(lambda hotkey: self.events.put(("hotkey", hotkey)))

        self.config = self.manager.load_config()
        self.font_size = self.config.get("font_size", "小")

        self.theme = self.config.get("theme", "light")
        self.colors = THEMES[self.theme]
        self.light_ttk_theme = ttk.Style().theme_use()

        self.current_path = None
        self.current_data = None
        self.selected_path = None

        self.loading = False

        self.drag_path = None
        self.drag_start = None
        self.drag_preview = None
        self.drag_target = None

        self.command_drag = None
        self.range_drag = None
        self.last_running = False

        self.windows = []

        self.build_ui()
        self.apply_theme()
        self.refresh_windows()
        self.refresh_tree()
        self.register_hotkey()

        self.root.after(100, self.resize_window_for_font)

        self.root.after(100, self.process_events)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def build_ui(self):
        self.panes = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        self.panes.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.left = ttk.Frame(self.panes, width=420)
        self.right = ttk.Frame(self.panes)

        self.panes.add(self.left, weight=1)
        self.panes.add(self.right, weight=2)

        self.build_tree()
        self.build_editor()
        self.build_log()

    def build_toolbar(self, parent):
        toolbar = ttk.Frame(parent)
        toolbar.pack(side=tk.LEFT)

        self.log_button = ttk.Button(
            toolbar, text="📖", width=3, command=self.toggle_log
        )

        self.log_button.pack(side=tk.LEFT, padx=(0, 3))

        self.add_tooltip(self.log_button, "執行日誌")

        self.font_button = ttk.Button(
            toolbar, text=self.font_size, width=3, command=self.cycle_font_size
        )

        self.font_button.pack(side=tk.LEFT, padx=(0, 3))

        self.add_tooltip(self.font_button, "切換字體大小")

        self.theme_button = ttk.Button(
            toolbar,
            text="☀" if self.theme == "light" else "☾",
            width=3,
            command=self.toggle_theme,
        )

        self.theme_button.pack(side=tk.LEFT, padx=(0, 3))

        self.add_tooltip(self.theme_button, "切換深淺色模式")

    def create_colored_button(self, parent, color="blue", **kwargs):
        background, active, foreground = self.colors[color]

        return tk.Button(
            parent,
            background=background,
            activebackground=active,
            foreground=foreground,
            activeforeground=foreground,
            disabledforeground=self.colors["disabled_foreground"],
            font="TkDefaultFont",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=8,
            pady=4,
            cursor="hand2",
            **kwargs,
        )

    def build_tree(self):
        header = ttk.Frame(self.left)
        header.pack(fill=tk.X, pady=(0, 6))

        self.add_file_icon = self.create_add_icon()
        self.add_folder_icon = self.create_add_icon(folder=True)

        self.add_file_button = self.create_colored_button(
            header, color="blue", image=self.add_file_icon, command=self.create_macro
        )

        self.add_file_button.config(relief="raised", borderwidth=1, padx=3, pady=2)

        self.add_file_button.pack(side=tk.LEFT, padx=(0, 3))

        self.add_tooltip(self.add_file_button, "新增空巨集")

        self.add_folder_button = ttk.Button(
            header, image=self.add_folder_icon, command=self.create_folder
        )

        self.add_folder_button.pack(side=tk.LEFT, padx=(0, 3))

        self.add_tooltip(self.add_folder_button, "新增資料夾")

        self.build_toolbar(header)

        self.tree = ttk.Treeview(
            self.left,
            columns=("hotkey", "status", "check", "delete"),
            displaycolumns=("hotkey", "status", "delete"),
            show="tree headings",
            selectmode="browse",
        )

        self.tree.heading("#0", text="名稱")
        self.tree.heading("hotkey", text="快捷鍵")
        self.tree.heading("status", text="啟用快捷鍵")
        self.tree.heading("delete", text="")

        self.tree.column("#0", width=170, minwidth=100)
        self.tree.column(
            "hotkey", width=100, minwidth=65, stretch=False, anchor="center"
        )
        self.tree.column("status", width=45, stretch=False, anchor="center")
        self.tree.column("delete", width=45, stretch=False, anchor="center")

        self.tree.pack(fill=tk.BOTH, expand=True)

        self.tree_status_lights = {}
        self.tree_separators = {}

        self.tree_header_separator = tk.Frame(
            self.tree, background=self.colors["separator"], height=1, borderwidth=0
        )

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)
        self.tree.bind("<ButtonPress-1>", self.on_tree_click)
        self.tree.bind("<ButtonRelease-1>", self.on_tree_release)

        self.tree.bind("<B1-Motion>", self.on_tree_drag)

        self.tree.tag_configure("drop_target", background=self.colors["drop_target"])

    def build_editor(self):
        self.title_var = tk.StringVar()

        title_row = ttk.Frame(self.right)
        self.title_row = title_row

        self.macro_hotkey_entry = None

        ttk.Label(title_row, textvariable=self.title_var, style="Title.TLabel").pack(
            side=tk.LEFT
        )

        self.editor_body = ttk.Frame(self.right)

        settings = ttk.Frame(self.editor_body)
        settings.pack(fill=tk.X)

        window_row = ttk.Frame(settings)
        window_row.pack(fill=tk.X, pady=(3, 10))

        ttk.Label(window_row, text="目標視窗").pack(side=tk.LEFT, padx=(0, 5))

        self.window_var = tk.StringVar()

        self.window_combo = ttk.Combobox(
            window_row,
            textvariable=self.window_var,
            state="readonly",
            postcommand=self.refresh_windows,
        )

        self.window_combo.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.window_combo.bind("<<ComboboxSelected>>", self.save_settings)

        mode_row = ttk.Frame(settings)
        mode_row.pack(fill=tk.X, pady=5)

        ttk.Label(mode_row, text="執行方式").pack(side=tk.LEFT)

        self.mode_options = {
            "僅執行一次": "once",
            "固定間隔重複": "interval",
            "固定時間後停止": "timed",
            "無限循環": "loop",
        }

        self.mode_var = tk.StringVar(value="僅執行一次")

        self.mode_combo = ttk.Combobox(
            mode_row,
            textvariable=self.mode_var,
            values=list(self.mode_options),
            state="readonly",
            width=14,
        )

        self.mode_combo.pack(side=tk.LEFT, padx=(5, 15))

        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_change)

        self.mode_label = ttk.Label(mode_row, text="每輪結束後等待")

        self.interval_var = tk.StringVar(value="30")

        self.interval_entry = ttk.Entry(
            mode_row,
            textvariable=self.interval_var,
            width=6,
            justify="center",
            state="disabled",
        )

        self.interval_entry.pack(side=tk.LEFT, padx=5)

        self.interval_entry.bind("<FocusOut>", self.save_settings)

        self.interval_entry.bind("<Return>", self.save_settings)

        self.seconds_label = ttk.Label(mode_row, text="秒")

        self.stop_label = ttk.Label(mode_row, text="後停止")

        command_header = ttk.Frame(self.editor_body)
        command_header.pack(fill=tk.X, pady=(5, 0))

        self.command_header = command_header

        ttk.Label(command_header, text="指令列表", style="Section.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )

        self.kind_var = tk.StringVar(value="鍵盤輸入")

        self.kind_combo = ttk.Combobox(
            command_header,
            textvariable=self.kind_var,
            values=("鍵盤輸入", "滑鼠點擊", "等待", "範圍重複執行"),
            state="readonly",
            width=10,
        )

        self.kind_combo.pack(side=tk.LEFT, padx=(0, 5))

        self.add_command_button = self.create_colored_button(
            command_header, color="blue", text="+ 新增指令", command=self.add_command
        )

        self.add_command_button.pack(side=tk.LEFT)

        self.macro_start_button = self.create_colored_button(
            command_header,
            color="green",
            text="執行",
            command=self.toggle_macro,
            state="disabled",
        )

        self.macro_start_button.pack(side=tk.RIGHT, padx=(0, 5))

        self.macro_status_light = self.create_status_light(command_header)

        self.macro_status_light.pack(side=tk.RIGHT, padx=(0, 3))

        self.macro_status_light.bind("<Button-1>", self.on_macro_status_click)

        command_area = ttk.Frame(self.editor_body)
        command_area.pack(fill=tk.BOTH, expand=True, pady=5)

        self.command_canvas = tk.Canvas(command_area, highlightthickness=0)

        self.command_scrollbar = ttk.Scrollbar(
            command_area, orient=tk.VERTICAL, command=self.command_canvas.yview
        )

        self.command_canvas.configure(yscrollcommand=self.command_scrollbar.set)

        self.command_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.commands = ttk.Frame(self.command_canvas)

        self.command_window = self.command_canvas.create_window(
            (0, 0), window=self.commands, anchor="nw"
        )

        self.commands.bind("<Configure>", self.update_command_scrollbar)

        self.command_canvas.bind("<Configure>", self.update_command_scrollbar)

        self.command_canvas.bind(
            "<Configure>",
            lambda event: self.command_canvas.itemconfigure(
                self.command_window, width=event.width
            ),
        )

        self.root.bind("<MouseWheel>", self.scroll_commands, add="+")

        self.saved_var = tk.StringVar()

        ttk.Label(self.editor_body, textvariable=self.saved_var).pack(
            anchor="e", pady=5
        )

        self.right.bind("<Button-1>", self.on_editor_blank_click)

        self.editor_body.bind("<Button-1>", self.on_editor_blank_click)

        self.command_canvas.bind("<Button-1>", self.on_editor_blank_click)

        self.commands.bind("<Button-1>", self.on_editor_blank_click)

    def on_editor_blank_click(self, event):
        self.root.focus_set()

        for combo in (self.window_combo, self.mode_combo, self.kind_combo):
            combo.selection_clear()

        return "break"

    def add_tooltip(self, widget, text):
        tooltip = None
        timer = None

        def show():
            nonlocal tooltip, timer

            timer = None

            tooltip = tk.Toplevel(self.root)
            tooltip.overrideredirect(True)
            tooltip.attributes("-topmost", True)

            x = widget.winfo_rootx()
            y = widget.winfo_rooty() + widget.winfo_height() + 5

            tooltip.geometry(f"+{x}+{y}")

            ttk.Label(
                tooltip, text=text, padding=(8, 5), relief="solid", borderwidth=1
            ).pack()

        def enter(event=None):
            nonlocal timer

            timer = widget.after(500, show)

        def leave(event=None):
            nonlocal tooltip, timer

            if timer is not None:
                widget.after_cancel(timer)
                timer = None

            if tooltip is not None:
                tooltip.destroy()
                tooltip = None

        widget.bind("<Enter>", enter)
        widget.bind("<Leave>", leave)
        widget.bind("<ButtonPress-1>", leave)
        widget.bind("<Destroy>", leave)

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

    def refresh_windows(self):
        self.windows = get_windows()

        titles = [window["title"] for window in self.windows]

        self.window_combo.config(values=titles)

    def update_editor_visibility(self):
        self.title_row.pack_forget()
        self.editor_body.pack_forget()

        if self.selected_path is not None:
            self.title_row.pack(fill=tk.X, pady=(0, 10))

        if self.current_path is not None:
            self.editor_body.pack(fill=tk.BOTH, expand=True)

    def clear_selection(self):
        self.current_path = None
        self.current_data = None
        self.selected_path = None

        self.title_var.set("")
        self.window_var.set("")
        self.mode_var.set("僅執行一次")
        self.interval_var.set("30")
        self.saved_var.set("")

        self.update_interval_state()
        self.refresh_commands()
        self.update_status()
        self.update_editor_visibility()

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

    def load_macro(self, path):
        self.loading = True

        try:
            self.current_path = Path(path)
            self.selected_path = Path(path)
            self.current_data = self.manager.load_macro(path)

            data = self.current_data
            repeat = data.get("repeat", {})

            self.title_var.set(data["name"])

            self.window_var.set(data.get("window_title", ""))

            mode = repeat.get("mode", "once")

            for label, value in self.mode_options.items():
                if value == mode:
                    self.mode_var.set(label)
                    break

            self.update_interval_state()

            self.interval_var.set(str(repeat.get("interval", 30)))

            self.refresh_commands()

        finally:
            self.loading = False
            self.update_editor_visibility()

    def toggle_macro(self):
        if not self.current_path:
            return

        if self.macro_hotkey_entry is not None:
            return

        path = self.current_path

        if self.runner.is_macro_running(path):
            self.runner.stop_macro(path)

        else:
            self.save_settings()

            macro = self.manager.load_macro(path)

            self.runner.start_macro(path, macro)

            self.register_hotkey()

        self.update_status()

    def process_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()

                if kind == "log":
                    self.log(value)

                elif kind == "hotkey":
                    self.handle_hotkey(value)

        except Empty:
            pass

        if not getattr(self, "closing", False) and self.macro_hotkey_entry is None:
            if self.runner.get_running_paths() != getattr(
                self, "registered_running_paths", set()
            ):
                self.register_hotkey()

        self.update_status()
        self.root.after(100, self.process_events)

    def close(self):
        self.closing = True

        self.hotkey.stop()
        self.runner.stop()

        def finish():
            if self.runner.is_running():
                self.root.after(100, finish)
            else:
                self.root.destroy()

        finish()
