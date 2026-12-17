"""About: version, check for updates (phrase list and new app versions), USP notice."""
from __future__ import annotations

import threading
from urllib.request import urlopen

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton

from labelkita.gui.logo import logo_pixmap
from labelkita.paths import user_dir
from labelkita.updates import UpdateError, apply_data_update, download

from .. import APP_NAME, __version__
from .. import updates
from .dialog_base import ScrollDialog
from .widgets import label, link


class _Done(QObject):
    finished = Signal(object)


class AboutDialog(ScrollDialog):
    def __init__(self, on_data_updated, fetch=urlopen, parent=None):
        super().__init__("About", APP_NAME, 520, 460, parent)
        self._on_updated, self._fetch = on_data_updated, fetch
        top = QHBoxLayout(); top.setSpacing(14)
        logo = QLabel(); logo.setPixmap(logo_pixmap(48)); logo.setFixedSize(48, 48)
        top.addWidget(logo)
        top.addWidget(label(f"Version {__version__}\nPicture labels for low literacy, from MyPhIS label PDFs. "
                            "Offline: patient details stay on this computer.", "K2StepText"), 1)
        self.body.addLayout(top)
        self.body.addSpacing(16)
        self.update_button = QPushButton("Check for updates")
        self.update_button.clicked.connect(self.start_check)
        row = QHBoxLayout(); row.addWidget(self.update_button); row.addStretch(1)
        self.body.addLayout(row)
        self.body.addSpacing(8)
        self.status = label("Downloads the latest phrase list. Sends nothing about you or your patients.",
                            "UpdateStatus")
        self.body.addWidget(self.status)
        self.download_link = link("Open the download page ↗")
        self.download_link.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(updates.RELEASES_PAGE)))
        self.download_link.hide()
        self.body.addWidget(self.download_link)
        self.body.addSpacing(16)
        self.body.addWidget(label("USP Pictograms © 1997 The United States Pharmacopeial Convention. Used under each "
                                  "user's own USP licence, unchanged. They are not included in this app.", "K2Small"))
        self.body.addStretch(1)
        self._done = _Done(); self._done.finished.connect(self._show_result)

    def start_check(self) -> None:
        self.update_button.setEnabled(False)
        self.update_button.setText("Checking…")
        threading.Thread(target=self._check, daemon=True).start()

    def _check(self) -> None:
        try:
            lines = []
            url = updates.latest_data_zip_url(self._fetch)
            if url:
                apply_data_update(download(url, self._fetch), user_dir() / "data")
                lines.append("The phrase list is up to date.")
            newer = updates.check(__version__, self._fetch)
            if newer:
                lines.append(f"{APP_NAME.split()[0]} {newer.version} is available. Download it, unzip it and use "
                             "it in place of this one.")
            else:
                lines.append(f"You have the latest version ({__version__}).")
            self._done.finished.emit(("ok", "\n".join(lines), bool(newer), bool(url)))
        except UpdateError as e:
            self._done.finished.emit(("error", f"Update check failed. {e}", False, False))

    def _show_result(self, result) -> None:
        kind, text, newer, data = result
        self.status.setText(text)
        self.status.setProperty("kind", kind)
        self.status.style().unpolish(self.status); self.status.style().polish(self.status)
        self.download_link.setVisible(newer)
        self.update_button.setEnabled(True)
        self.update_button.setText("Check for updates")
        if data and self._on_updated:
            self._on_updated()
