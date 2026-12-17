"""LabelKita 2.0 entry point."""
from __future__ import annotations

import sys
from pathlib import Path

from labelkita2 import APP_NAME, __version__  # noqa: F401
from labelkita2.paths import use_home


def load_table():
    from labelkita.app import master_table_path
    from labelkita.phrases import PhraseTable
    return PhraseTable.load(master_table_path(), None)  # 2.0 has no local phrases (no translation)


def build_window():
    from labelkita.paths import user_dir
    from labelkita2.gui.main_window import MainWindow
    from labelkita2.settings import Settings
    w = MainWindow(load_table(), Settings(user_dir() / "settings.json"))
    w.reload_table = load_table
    return w


def main() -> int:
    use_home()  # before anything reads labelkita.paths.user_dir()
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    from labelkita2.gui.logo import logo_icon
    from labelkita.paths import user_dir
    from labelkita2.gui import style
    from labelkita2.settings import Settings
    style.apply(app, Settings(user_dir() / "settings.json").skin)
    app.setWindowIcon(logo_icon())
    w = build_window()
    w.show_fitted()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".pdf"):
        w.open_pdf(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
