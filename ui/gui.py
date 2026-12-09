import tkinter as tk
import customtkinter as ctk
import ctypes
import time
from ctypes import wintypes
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
from ui.macro_actions import MacroActionsMixin
from ui.tree_drag import TreeDragMixin
from ui.macro_editor import MacroEditorMixin
from ui.log import LogMixin
from core.input_recorder import InputRecorder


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
    MacroActionsMixin,
    TreeDragMixin,
    MacroEditorMixin,
    LogMixin,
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
        self.recorder = None
        self.recording_bar = None
        self.recording_bar_stop_button = None
        self.recording_started_at = None
        self.recording_timer_id = None
        self.recording_bar_drag = None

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
        toolbar.pack(side=tk.RIGHT)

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

        self.tree.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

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
        self.saved_var = tk.StringVar()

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

        self.execution_mode_options = {
            "背景執行": "background",
            "前景執行": "foreground",
        }

        self.execution_mode_var = tk.StringVar(value="背景執行")

        ttk.Label(window_row, text="執行模式").pack(side=tk.LEFT, padx=(0, 5))

        self.execution_mode_combo = ttk.Combobox(
            window_row,
            textvariable=self.execution_mode_var,
            values=list(self.execution_mode_options),
            state="readonly",
            width=10,
        )

        self.execution_mode_combo.pack(side=tk.LEFT, padx=(0, 12))

        self.execution_mode_combo.bind(
            "<<ComboboxSelected>>",
            self.on_execution_mode_change,
        )

        self.window_label = ttk.Label(window_row, text="目標視窗")

        self.window_label.pack(side=tk.LEFT, padx=(0, 5))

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
            width=4,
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

        ttk.Label(
            command_header,
            textvariable=self.saved_var,
        ).pack(side=tk.RIGHT, padx=5)

        ttk.Label(command_header, text="指令列表", style="Section.TLabel").pack(
            side=tk.LEFT, padx=(0, 8)
        )

        self.kind_var = tk.StringVar(value="鍵盤輸入")

        self.kind_combo = ttk.Combobox(
            command_header,
            textvariable=self.kind_var,
            values=("鍵盤", "滑鼠", "等待", "範圍重複執行"),
            state="readonly",
            width=10,
        )

        self.kind_combo.pack(side=tk.LEFT, padx=(0, 5))

        self.add_command_button = self.create_colored_button(
            command_header, color="blue", text="+ 新增指令", command=self.add_command
        )

        self.add_command_button.pack(side=tk.LEFT)

        self.record_button = self.create_colored_button(
            command_header,
            color="blue",
            text="● 錄製",
            command=self.toggle_recording,
        )

        self.record_button.pack(side=tk.LEFT, padx=(5, 0))

        self.add_tooltip(self.record_button, "錄製鍵盤與滑鼠操作")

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

        command_area = ctk.CTkFrame(
            self.editor_body,
            corner_radius=8,
            border_width=1,
            border_color=self.colors["border"],
            fg_color=ttk.Style().lookup("TFrame", "background"),
            bg_color=ttk.Style().lookup("TFrame", "background"),
        )

        command_area.pack(fill=tk.BOTH, expand=True, pady=(5, 0))

        self.command_area = command_area

        self.command_canvas = tk.Canvas(
            command_area,
            highlightthickness=0,
        )

        self.command_scrollbar = ttk.Scrollbar(
            command_area,
            orient=tk.VERTICAL,
            command=self.command_canvas.yview,
        )

        self.command_canvas.configure(yscrollcommand=self.command_scrollbar.set)

        self.command_canvas.pack(
            side=tk.LEFT,
            fill=tk.BOTH,
            expand=True,
            padx=8,
            pady=8,
        )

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

    def refresh_windows(self):
        self.windows = get_windows()

        titles = [window["title"] for window in self.windows]

        self.window_combo.config(values=titles)

    def show_recording_bar(self, hwnd):
        self.recording_started_at = time.monotonic()

        bar = tk.Toplevel(self.root)
        self.recording_bar = bar

        bar.overrideredirect(True)
        bar.attributes("-topmost", True)
        bar.configure(bg="#202124")

        width = 126
        height = 34
        x = self.root.winfo_screenwidth() - width - 20

        bar.geometry(f"{width}x{height}+{x}+20")

        stop_button = tk.Button(
            bar,
            text="■",
            command=self.toggle_recording,
            bg="#d5002b",
            fg="white",
            activebackground="#b00020",
            activeforeground="white",
            relief="flat",
            bd=0,
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
            width=3,
        )
        stop_button.pack(side=tk.LEFT, padx=(5, 8), pady=4)
        self.recording_bar_stop_button = stop_button

        timer_label = tk.Label(
            bar,
            text="00:00:00",
            bg="#202124",
            fg="white",
            font=("Segoe UI", 10, "bold"),
        )
        timer_label.pack(side=tk.LEFT, padx=(0, 8))

        for widget in (bar, timer_label):
            widget.bind("<ButtonPress-1>", self.start_recording_bar_drag)
            widget.bind("<B1-Motion>", self.drag_recording_bar)

        self.update_recording_bar()

        # 將指定遊戲視窗帶到前景
        user32 = ctypes.windll.user32
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)

    def update_recording_bar(self):
        if not self.recording_bar or not self.recording_bar.winfo_exists():
            return

        elapsed = int(time.monotonic() - self.recording_started_at)

        hours = elapsed // 3600
        minutes = (elapsed % 3600) // 60
        seconds = elapsed % 60

        self.recording_bar.winfo_children()[1].config(
            text=f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        )

        self.recording_timer_id = self.root.after(
            250,
            self.update_recording_bar,
        )

    def start_recording_bar_drag(self, event):
        self.recording_bar_drag = (
            event.x_root - self.recording_bar.winfo_x(),
            event.y_root - self.recording_bar.winfo_y(),
        )

    def drag_recording_bar(self, event):
        if not self.recording_bar_drag:
            return

        x = event.x_root - self.recording_bar_drag[0]
        y = event.y_root - self.recording_bar_drag[1]

        self.recording_bar.geometry(f"+{x}+{y}")

    def close_recording_bar(self):
        if self.recording_timer_id is not None:
            self.root.after_cancel(self.recording_timer_id)
            self.recording_timer_id = None

        if self.recording_bar and self.recording_bar.winfo_exists():
            self.recording_bar.destroy()

        self.recording_bar = None
        self.recording_started_at = None
        self.recording_bar_drag = None
        self.recording_bar_stop_button = None

    def toggle_recording(self):
        if not self.current_data:
            return

        # 停止錄製
        if self.recorder and self.recorder.recording:
            commands = self.recorder.stop()
            self.recorder = None

            self.close_recording_bar()

            self.current_data["commands"].extend(commands)

            self.save_current()
            self.refresh_commands()

            self.record_button.config(text="● 錄製")

            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()

            return

        # 確認背景執行目標
        execution_mode = self.execution_mode_var.get()
        hwnd = None

        if execution_mode == "背景執行":
            window = find_window(self.window_var.get())

            if not window:
                messagebox.showerror(
                    "錄製失敗",
                    "找不到唯一的目標視窗",
                )
                return

            hwnd = window["hwnd"]

        # 座標轉換
        def coordinate_transform(x, y):
            if execution_mode == "前景執行":
                return x, y

            point = wintypes.POINT(int(x), int(y))
            user32 = ctypes.windll.user32

            success = user32.ScreenToClient(
                hwnd,
                ctypes.byref(point),
            )

            if not success:
                raise ctypes.WinError()

            return point.x, point.y

        # 排除錄製按鈕所在區域
        left = self.record_button.winfo_rootx()
        top = self.record_button.winfo_rooty()
        right = left + self.record_button.winfo_width()
        bottom = top + self.record_button.winfo_height()

        def ignore_position(x, y):
            if left <= x <= right and top <= y <= bottom:
                return True

            if self.recording_bar_stop_button:
                button = self.recording_bar_stop_button

                bx = button.winfo_rootx()
                by = button.winfo_rooty()
                br = bx + button.winfo_width()
                bb = by + button.winfo_height()

                if bx <= x <= br and by <= y <= bb:
                    return True

            return False

        self.recorder = InputRecorder(
            coordinate_transform=coordinate_transform,
            ignore_position=ignore_position,
        )

        try:
            self.recorder.start()
        except Exception as error:
            self.recorder = None
            messagebox.showerror("錄製失敗", str(error))
            return

        self.record_button.config(text="■ 停止")

        if execution_mode == "背景執行":
            self.show_recording_bar(hwnd)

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

        if self.recorder:
            self.recorder.stop()
            self.recorder = None

        self.close_recording_bar()

        def finish():
            if self.runner.is_running():
                self.root.after(100, finish)
            else:
                self.root.destroy()

        finish()
