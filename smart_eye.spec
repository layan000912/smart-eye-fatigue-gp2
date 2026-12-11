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

# PyQt5 ships an old Microsoft C++ runtime (14.26) in PyQt5/Qt5/bin, and PyInstaller puts that folder on
# the DLL search path. MediaPipe needs a newer one, so on laptops it failed with "DLL load failed while
# importing _framework_bindings" and the camera could not start. Use the build machine's current runtime
# everywhere instead (it is backward compatible with Qt), and also place it next to SmartEye.exe.
if os.name == "nt":
    _sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    _runtime = {"msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "vcruntime140.dll",
                "vcruntime140_1.dll", "concrt140.dll"}
    _fixed = []
    for _dest, _src, _kind in a.binaries:
        _name = os.path.basename(_dest).lower()
        if _name in _runtime and os.path.exists(os.path.join(_sys32, _name)):
            _src = os.path.join(_sys32, _name)
        _fixed.append((_dest, _src, _kind))
    _present = {d.lower() for d, _s, _k in _fixed}
    for _name in sorted(_runtime):
        if _name not in _present and os.path.exists(os.path.join(_sys32, _name)):
            _fixed.append((_name, os.path.join(_sys32, _name), "BINARY"))
    a.binaries = _fixed
pyz = PYZ(a.pure)
icon = "assets/logo.ico" if os.path.exists("assets/logo.ico") else None
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SmartEye", console=False, icon=icon)
coll = COLLECT(exe, a.binaries, a.datas, name="SmartEye")
