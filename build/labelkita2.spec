# PyInstaller spec for LabelKita 2.0 (the picture app): one-folder portable build, no installer.
# Build:  pyinstaller build/labelkita2.spec --noconfirm --distpath dist --workpath build/out2
from pathlib import Path

ROOT = Path(SPECPATH).parent
PKG = ROOT / "src" / "labelkita"
PKG2 = ROOT / "src" / "labelkita2"

a = Analysis(
    [str(PKG2 / "app.py")],
    pathex=[str(ROOT / "src")],
    datas=[(str(PKG / "data"), "labelkita/data"), (str(PKG / "fonts"), "labelkita/fonts"),
           (str(PKG2 / "data"), "labelkita2/data")],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtPrintSupport"],
    excludes=["tkinter", "PIL", "pypdfium2", "pypdfium2_raw", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtMultimedia", "PySide6.QtQuick", "PySide6.QtQml"],
)
# Leave out parts of Qt and Python the app never uses, to keep the download small:
# software OpenGL, Qt Quick/QML, Qt's own PDF viewer, the on-screen keyboard, Qt's UI translations
# (the app's own wording is English), and the PDF image tools (Pillow, pdfium) that only
# pdfplumber's picture export uses.
_UNUSED = ("opengl32sw", "Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6VirtualKeyboard", "Qt6Wayland", "Qt6EglFS",
           "libQt6Quick", "libQt6Qml", "libQt6Pdf", "libQt6VirtualKeyboard", "libQt6Wayland", "libQt6EglFS")


def _keep(entry):
    dest = entry[0].replace("\\", "/")
    name = dest.rsplit("/", 1)[-1]
    if name.startswith(_UNUSED):
        return False
    if "/Qt/translations/" in "/" + dest or "/translations/qt" in dest:
        return False
    return True


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LabelKita2", console=False, upx=False,
          icon=str(ROOT / "build" / "icon2.ico"))
coll = COLLECT(exe, a.binaries, a.datas, name="LabelKita2", upx=False)
