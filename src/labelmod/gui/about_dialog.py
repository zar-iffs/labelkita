"""About: version, check for updates, export my additions."""
from __future__ import annotations

from pathlib import Path
from urllib.request import urlopen

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .. import __version__
from ..paths import user_dir
from ..phrases import PhraseTable
from ..updates import UpdateError, apply_data_update, check_for_update, download


class AboutDialog(QDialog):
    def __init__(self, table: PhraseTable, on_data_updated, fetch=urlopen, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self._table, self._on_updated, self._fetch = table, on_data_updated, fetch
        v = QVBoxLayout(self)
        v.addWidget(QLabel(f"<b>Pharmacy Label Modifier</b> version {__version__}<br>"
                           "Works offline. Patient details never leave this computer.<br>"
                           "'Check for updates' only downloads the phrase list, pictograms and app."))
        n = len(table.local_entries())
        v.addWidget(QLabel(f"Phrases added on this computer: {n}"))
        row = QHBoxLayout()
        self.update_button = QPushButton("Check for updates")
        self.update_button.clicked.connect(self.check_updates)
        self.export_button = QPushButton("Export my additions…")
        self.export_button.clicked.connect(lambda: self.export_additions())
        row.addWidget(self.update_button); row.addWidget(self.export_button)
        v.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        self._app_url = None
        self.app_button = QPushButton("Download new app version")
        self.app_button.hide()
        self.app_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self._app_url)))
        v.addWidget(self.app_button)

    def check_updates(self) -> None:
        try:
            info = check_for_update(__version__, fetch=self._fetch)
            if info is None:
                self.status.setText("You have the latest version.")
                return
            msg = f"Version {info.version} is available. {info.notes}".strip()
            if info.data_zip_url:
                apply_data_update(download(info.data_zip_url, fetch=self._fetch), user_dir() / "data")
                self._on_updated()
                msg += "\nThe phrase list and pictograms have been updated."
            if info.app_zip_url:
                self._app_url = info.app_zip_url
                self.app_button.show()
            self.status.setText(msg)
        except UpdateError as e:
            self.status.setText(str(e))

    def export_additions(self, dest: Path | None = None) -> None:
        if dest is None:
            path, _ = QFileDialog.getSaveFileName(self, "Export my additions", "my-phrase-additions.csv",
                                                  "CSV files (*.csv)")
            if not path:
                return
            dest = Path(path)
        n = self._table.export_local(dest)
        self.status.setText(f"{n} phrase(s) saved to {dest}. Send this file to the phrase list keeper.")
