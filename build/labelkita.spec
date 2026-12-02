# PyInstaller spec: one-folder portable build (no installer, no admin rights).
# Build:  pyinstaller build/labelkita.spec --noconfirm --distpath dist --workpath build/out
from pathlib import Path

ROOT = Path(SPECPATH).parent
PKG = ROOT / "src" / "labelkita"

a = Analysis(
    [str(PKG / "app.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(PKG / "data"), "labelkita/data"), (str(PKG / "fonts"), "labelkita/fonts")],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtPrintSupport"],
    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtMultimedia", "PySide6.QtQuick", "PySide6.QtQml"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LabelKita", console=False, upx=False,
          icon=str(ROOT / "build" / "icon.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="LabelKita", upx=False)
