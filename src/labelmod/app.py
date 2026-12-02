"""Entry point."""
from __future__ import annotations

import sys
from pathlib import Path

from .paths import user_dir
from .phrases import MASTER_PATH, PhraseTable

__version__ = "0.1.0"


def master_table_path() -> Path:
    """A phrase table downloaded by 'Check for updates' replaces the one shipped with the app."""
    updated = user_dir() / "data" / "phrases.csv"
    return updated if updated.exists() else MASTER_PATH


def build_window():
    from .gui.main_window import MainWindow
    home = user_dir()
    table = PhraseTable.load(master_table_path(), home / "local_phrases.csv")
    return MainWindow(table, home / "settings.json")


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    app.setApplicationName("Pharmacy Label Modifier")
    w = build_window()
    w.show()
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".pdf"):
        w.open_pdf(Path(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
