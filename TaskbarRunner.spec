# -*- mode: python ; coding: utf-8 -*-
from pathlib import PureWindowsPath

QT_KEEP = {
    "qt6core.dll",
    "qt6gui.dll",
    "qt6widgets.dll",
    "qtcore.pyd",
    "qtgui.pyd",
    "qtwidgets.pyd",
    "pyside6.abi3.dll",
    "qwindows.dll",
    "qmodernwindowsstyle.dll",
    "qico.dll",
}
UNUSED_DLLS = {"libcrypto-3-x64.dll", "libssl-3-x64.dll"}


def is_needed(entry):
    path = PureWindowsPath(entry[0].lower())
    if path.parts[0] == "pyside6":
        return path.name in QT_KEEP or path.name.startswith(("msvcp", "vcruntime", "concrt"))
    return path.name not in UNUSED_DLLS


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=[("assets/icons/taskbar_runner.ico", "assets/icons")],
    hiddenimports=["comtypes.client", "comtypes.stream"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PIL", "numpy", "tkinter", "setuptools", "pkg_resources", "PySide6.QtNetwork", "pytest"],
    noarchive=False,
    optimize=0,
)
a.binaries = [e for e in a.binaries if is_needed(e)]
a.datas = [e for e in a.datas if is_needed(e)]
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="TaskbarRunner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=["assets/icons/taskbar_runner.ico"],
)
