import tkinter as tk
from tkinter import messagebox


class HotkeyUIMixin:
    def register_hotkey(self):
        hotkeys = []
        errors = []

        running_paths = self.runner.get_running_paths()
        self.registered_running_paths = running_paths

        for path in self.manager.get_all_macros():
            macro = self.manager.load_macro(path)

            if macro.get("enabled", False) or path.resolve() in running_paths:
                hotkeys.append(macro.get("hotkey", ""))

        try:
            errors = self.hotkey.start(hotkeys)

            for error in errors:
                self.log(error)

            if not errors:
                self.log("快捷鍵已更新")

        except Exception as error:
            errors = [str(error)]
            self.log(str(error))

        self.update_status()

        return errors

    def configure_macro_hotkey(self, path):
        if self.runner.is_running():
            return

        if self.macro_hotkey_entry is not None:
            self.root.focus_set()
            return

        if not path or not path.is_file():
            return

        bounds = self.tree.bbox(str(path), "hotkey")

        if not bounds:
            return

        macro = self.manager.load_macro(path)
        old = macro.get("hotkey", "")

        value = ""

        self.hotkey.stop()

        def receive_key(key):
            nonlocal value
            value = key

        entry = self.create_key_capture(self.tree, "", receive_key)

        self.macro_hotkey_entry = entry

        entry.configure(justify="center", width=18)

        x, y, width, height = bounds

        entry.place(x=x, y=y, width=width, height=height)

        finished = False
        click_binding = None

        def finish(event=None, cancel=False):
            nonlocal finished, value

            if finished:
                return

            finished = True

            if cancel:
                value = old

            if click_binding is not None:
                self.root.unbind("<Button-1>", click_binding)

            self.macro_hotkey_entry = None
            entry.destroy()

            try:
                if value:
                    self.hotkey.parse(value)

                macro = self.manager.load_macro(path)
                macro["hotkey"] = value

                self.manager.save(path, macro)

                errors = self.register_hotkey()

                if errors:
                    macro["hotkey"] = old
                    self.manager.save(path, macro)

                    raise RuntimeError("\n".join(errors))

                if self.current_path == path:
                    self.current_data["hotkey"] = value

                if self.tree.exists(str(path)):
                    self.tree.set(str(path), "hotkey", value or "—")

            except Exception as error:
                messagebox.showerror("快捷鍵設定失敗", str(error))

            self.register_hotkey()
            self.update_status()

        def confirm(event=None):
            finish()
            return "break"

        def outside_click(event):
            if event.widget != entry:
                finish()

        entry.bind("<FocusOut>", finish, add="+")

        entry.bind("<Return>", confirm)

        entry.bind("<Escape>", lambda event: (finish(cancel=True), "break")[1])

        click_binding = self.root.bind("<Button-1>", outside_click, add="+")

        entry.focus_set()
        entry.select_range(0, tk.END)

    def handle_hotkey(self, hotkey):
        if self.macro_hotkey_entry is not None:
            return

        binding = self.hotkey.parse(hotkey)

        matched = {}

        for path in self.manager.get_all_macros():
            macro = self.manager.load_macro(path)

            if macro.get("hotkey") and self.hotkey.parse(macro["hotkey"]) == binding:
                matched[path] = macro

        running = [path for path in matched if self.runner.is_macro_running(path)]

        if running:
            for path in running:
                self.runner.stop_macro(path)

        else:
            enabled = {
                path: macro
                for path, macro in matched.items()
                if macro.get("enabled", False)
            }

            self.runner.start(enabled)

        self.update_status()
