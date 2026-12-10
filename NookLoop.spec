from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules


PROJECT_DIR = Path(SPECPATH).resolve()

customtkinter_datas, customtkinter_binaries, customtkinter_hiddenimports = (
    collect_all("customtkinter")
)
frida_datas, frida_binaries, frida_hiddenimports = collect_all("frida")

hiddenimports = (
    customtkinter_hiddenimports
    + frida_hiddenimports
    + collect_submodules("pynput")
)

datas = (
    customtkinter_datas
    + frida_datas
    + [
        (str(PROJECT_DIR / "assets" / "icon.ico"), "assets"),
        (str(PROJECT_DIR / "data" / "config.default.json"), "data"),
    ]
)

binaries = customtkinter_binaries + frida_binaries

a = Analysis(
    [str(PROJECT_DIR / "main.py")],
    pathex=[str(PROJECT_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NookLoop",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(PROJECT_DIR / "assets" / "icon.ico"),
    contents_directory="NookLoop_Data",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="NookLoop",
)
