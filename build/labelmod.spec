# PyInstaller spec: one-folder portable build (no installer, no admin rights).
# Build:  pyinstaller build/labelmod.spec --noconfirm --distpath dist --workpath build/out
from pathlib import Path

ROOT = Path(SPECPATH).parent
PKG = ROOT / "src" / "labelmod"

a = Analysis(
    [str(PKG / "app.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(PKG / "data"), "labelmod/data"), (str(PKG / "fonts"), "labelmod/fonts")],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtPrintSupport"],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtMultimedia", "PySide6.QtQuick", "PySide6.QtQml"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LabelModifier", console=False, upx=False,
          icon=str(ROOT / "build" / "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="LabelModifier", upx=False)
