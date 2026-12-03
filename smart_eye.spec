# PyInstaller recipe:  pyinstaller smart_eye.spec --noconfirm
import os
from PyInstaller.utils.hooks import collect_all

datas = [("assets", "assets"), ("database/schema.sql", "database"), (".env.example", ".")]
binaries, hiddenimports = [], ["screen_brightness_control"]
for package in ("mediapipe",):  # bundles the face-mesh model files and native libraries
    d, b, h = collect_all(package)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["smart_eye_app.py"],
    pathex=["."],
    datas=datas,
    binaries=binaries,
    hiddenimports=hiddenimports,
    excludes=["tkinter", "pytest", "jax", "jaxlib", "scipy", "IPython", "notebook"],
)
pyz = PYZ(a.pure)
icon = "assets/logo.ico" if os.path.exists("assets/logo.ico") else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SmartEye", console=False, icon=icon)
coll = COLLECT(exe, a.binaries, a.datas, name="SmartEye")
