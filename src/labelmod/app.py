"""Entry point."""
from __future__ import annotations

import sys
from pathlib import Path

from labelmod import __version__  # noqa: F401
from labelmod.paths import user_dir
from labelmod.phrases import MASTER_PATH, PhraseTable


def master_table_path() -> Path:
    """A phrase table downloaded by 'Check for updates' replaces the one shipped with the app."""
    updated = user_dir() / "data" / "phrases.csv"
    return updated if updated.exists() else MASTER_PATH


def build_window():
    from labelmod.gui.main_window import MainWindow
    home = user_dir()
    table = PhraseTable.load(master_table_path(), home / "local_phrases.csv")
    w = MainWindow(table, home / "settings.json")
    w.reload_table = lambda: PhraseTable.load(master_table_path(), home / "local_phrases.csv")
    return w


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName("Pharmacy Label Modifier")
    from labelmod.gui import theme
    import json
    try:
        skin = json.loads((user_dir() / "settings.json").read_text(encoding="utf-8")).get("skin", theme.DEFAULT_SKIN)
    except (OSError, ValueError, AttributeError):
        skin = theme.DEFAULT_SKIN
    theme.apply(app, skin)
    from labelmod.gui.logo import logo_icon
    app.setWindowIcon(logo_icon())
    w = build_window()
    w.show()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".pdf"):
        w.open_pdf(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
