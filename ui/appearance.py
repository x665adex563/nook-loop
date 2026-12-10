import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageTk

from ui.theme import THEMES, apply_ttk_theme, apply_titlebar_theme


class AppearanceMixin:
    def create_status_light(self, parent):
        return tk.Canvas(
            parent,
            width=18,
            height=18,
            highlightthickness=0,
            borderwidth=0,
            background=ttk.Style().lookup("TFrame", "background"),
        )

    def draw_status_light(self, canvas, status):
        canvas.delete("all")

        colors = {"running": "#22A447", "enabled": "#D6A500"}

        if status in colors:
            canvas.create_oval(4, 4, 14, 14, fill=colors[status], outline="")

        elif status == "idle":
            canvas.create_oval(4, 4, 14, 14, fill="", outline="#808080", width=1)

    def resize_window_for_font(self):
        width, height = {"小": (1200, 650), "中": (1500, 800), "大": (1850, 950)}[
            self.font_size
        ]

        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        width = min(width, screen_width - 40)
        height = min(height, screen_height - 100)

        if self.root.state() == "zoomed":
            self.root.state("normal")

        self.root.geometry(f"{width}x{height}")

        self.root.after(100, self.resize_panes_for_font)

    def resize_panes_for_font(self):
        self.panes.sashpos(0, int(self.panes.winfo_width() * 0.38))

        self.update_tree_status()

    def update_colored_buttons(self):
        for button, color in (
            (self.add_file_button, "blue"),
            (self.add_command_button, "blue"),
            (self.macro_start_button, "green"),
            (self.record_button, "blue"),
        ):
            background, active, foreground = self.colors[color]

            button.configure(
                background=background,
                activebackground=active,
                foreground=foreground,
                activeforeground=foreground,
                disabledforeground=self.colors["disabled_foreground"],
            )

    def update_status_light_backgrounds(self):
        background = ttk.Style().lookup("TFrame", "background")

        self.macro_status_light.configure(background=background)

    def update_log_theme(self):
        if self.theme == "light":
            self.log_text.configure(**self.light_log_colors)
        else:
            self.log_text.configure(
                background=self.colors["input"],
                foreground=self.colors["foreground"],
                insertbackground=self.colors["foreground"],
                selectbackground=self.colors["selection"],
                selectforeground=self.colors["foreground"],
                highlightbackground=self.colors["border"],
                highlightcolor=self.colors["border"],
            )

    def update_combobox_theme(self):
        if self.theme == "dark":
            colors = {
                "background": self.colors["input"],
                "foreground": self.colors["foreground"],
                "selectbackground": self.colors["selection"],
                "selectforeground": self.colors["foreground"],
            }
        else:
            colors = {
                "background": "SystemWindow",
                "foreground": "SystemWindowText",
                "selectbackground": "SystemHighlight",
                "selectforeground": "SystemHighlightText",
            }

        for combo in (
            self.execution_mode_combo,
            self.window_combo,
            self.mode_combo,
            self.kind_combo,
        ):
            popdown = combo.tk.call("ttk::combobox::PopdownWindow", str(combo))

            combo.tk.call(
                f"{popdown}.f.l",
                "configure",
                *[
                    value
                    for key, color in colors.items()
                    for value in (f"-{key}", color)
                ],
            )

    def apply_theme(self):
        apply_ttk_theme(self.root, self.theme, self.light_ttk_theme)

        style = ttk.Style()

        self.apply_font_size()
        self.update_colored_buttons()
        self.update_status_light_backgrounds()
        self.update_log_theme()
        self.update_combobox_theme()

        for row in self.commands.winfo_children():
            for widget in row.winfo_children():
                if isinstance(widget, tk.Frame):
                    widget.configure(background=self.colors["separator"])

        self.tree.tag_configure("drop_target", background=self.colors["drop_target"])

        self.root.after_idle(lambda: apply_titlebar_theme(self.root, self.theme))

        background = ttk.Style().lookup("TFrame", "background")

        self.command_area.configure(
            border_color=self.colors["border"],
            fg_color=background,
            bg_color=background,
        )

        self.command_canvas.configure(background=background)

        self.update_status()

    def toggle_theme(self):
        self.theme = "dark" if self.theme == "light" else "light"

        self.colors = THEMES[self.theme]

        self.theme_button.config(text="☀" if self.theme == "light" else "☾")

        self.apply_theme()

        if self.current_data:
            self.refresh_commands()

        self.config["theme"] = self.theme
        self.manager.save_config(self.config)

    def cycle_font_size(self):
        sizes = ["小", "中", "大"]

        index = sizes.index(self.font_size)

        self.font_size = sizes[(index + 1) % len(sizes)]

        self.apply_font_size()
        self.resize_window_for_font()

        self.config["font_size"] = self.font_size
        self.manager.save_config(self.config)

    def apply_font_size(self):
        size, title_size, row_height = {
            "小": (12, 17, 30),
            "中": (16, 21, 40),
            "大": (20, 25, 50),
        }[self.font_size]

        for name in (
            "TkDefaultFont",
            "TkTextFont",
            "TkHeadingFont",
            "TkMenuFont",
            "TkCaptionFont",
            "TkSmallCaptionFont",
            "TkIconFont",
            "TkTooltipFont",
        ):
            tkfont.nametofont(name).configure(family="Microsoft JhengHei", size=size)

        style = ttk.Style()

        style.configure("CommandMuted.TLabel", foreground=self.colors["muted"])

        style.configure(
            "RangeHandle.TLabel",
            foreground="#4A90D9",
            background=self.colors["surface"],
            padding=(4, 0),
        )

        style.configure(
            "CommandDelete.TButton",
            background=self.colors["background"],
            foreground=self.colors["muted"],
            borderwidth=0,
            relief="flat",
        )

        style.map(
            "CommandDelete.TButton",
            background=[("active", self.colors["surface"])],
            foreground=[("active", self.colors["foreground"])],
        )

        style.configure(".", font=("Microsoft JhengHei", size))

        style.configure("TEntry", padding=(4, 3))

        style.configure("Note.TEntry", foreground=self.colors["foreground"])

        style.configure("NotePlaceholder.TEntry", foreground=self.colors["muted"])

        style.configure("TCombobox", padding=(4, 3))

        style.configure("TButton", anchor="center", padding=(6, 3))

        style.configure(
            "Treeview", font=("Microsoft JhengHei", size), rowheight=row_height
        )

        style.configure("Treeview.Heading", font=("Microsoft JhengHei", size))

        style.configure("Title.TLabel", font=("Microsoft JhengHei", title_size, "bold"))

        style.configure("Section.TLabel", font=("Microsoft JhengHei", size + 2, "bold"))

        self.font_button.config(text=self.font_size)

        self.log_text.config(font=("Microsoft JhengHei", size + 1))

        icon_size = {"小": 17, "中": 21, "大": 25}[self.font_size]

        self.add_file_icon = self.create_add_icon(size=icon_size)

        self.add_folder_icon = self.create_add_icon(folder=True, size=icon_size)

        self.add_file_button.config(image=self.add_file_icon)

        self.add_folder_button.config(image=self.add_folder_icon)

        self.root.update_idletasks()

        self.add_file_button.config(
            width=self.add_folder_button.winfo_reqwidth() - 2,
            height=self.add_folder_button.winfo_reqheight() - 2,
            padx=0,
            pady=0,
            borderwidth=1,
        )

        hotkey_width, status_width, delete_width = {
            "小": (100, 100, 45),
            "中": (130, 130, 60),
            "大": (160, 160, 75),
        }[self.font_size]

        self.tree.column("hotkey", width=hotkey_width)

        self.tree.column("status", width=status_width)

        self.tree.column("delete", width=delete_width)

        self.root.after_idle(self.align_command_fields)

        style.configure(
            "Command.TEntry",
            bordercolor=self.colors["separator"],
            lightcolor=self.colors["separator"],
            darkcolor=self.colors["separator"],
        )

        style.configure(
            "Note.TEntry",
            bordercolor=self.colors["separator"],
            lightcolor=self.colors["separator"],
            darkcolor=self.colors["separator"],
        )

    def create_add_icon(self, folder=False, size=18):
        image = Image.new("RGBA", (48, 48))
        draw = ImageDraw.Draw(image)

        color = self.colors["icon"]

        if folder:
            draw.line(
                [(5, 39), (5, 10), (19, 10), (24, 16), (43, 16), (43, 39), (5, 39)],
                fill=color,
                width=3,
            )
        else:
            draw.line(
                [(10, 5), (29, 5), (39, 15), (39, 43), (10, 43), (10, 5)],
                fill=color,
                width=3,
            )

            draw.line([(29, 5), (29, 15), (39, 15)], fill=color, width=3)

        draw.line([(18, 28), (30, 28)], fill=color, width=3)

        draw.line([(24, 22), (24, 34)], fill=color, width=3)

        image = image.resize((size, size), Image.Resampling.LANCZOS)

        return ImageTk.PhotoImage(image)
