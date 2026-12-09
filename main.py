import ctypes
import customtkinter as ctk

from ui.gui import App


def main():
    ctypes.windll.user32.SetProcessDPIAware()

    root = ctk.CTk()

    App(root)

    root.mainloop()


if __name__ == "__main__":
    main()
