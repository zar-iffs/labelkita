"""About: version, check for updates, export my additions."""
from __future__ import annotations

import threading
from pathlib import Path
from urllib.request import urlopen

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from .. import __version__
from ..paths import user_dir
from ..phrases import PhraseTable
from ..updates import UpdateError, apply_data_update, check_for_update, download


class _Done(QObject):
    """Carries the result of a background update check back to the screen."""
    finished = Signal(object)


class AboutDialog(QDialog):
    def __init__(self, table: PhraseTable, on_data_updated, fetch=urlopen, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About")
        self._table, self._on_updated, self._fetch = table, on_data_updated, fetch
        self.setMinimumWidth(460)
        outer = QVBoxLayout(self); outer.setContentsMargins(24, 20, 24, 20); outer.setSpacing(10)
        # on a small screen with large Windows scaling the text scrolls; Close always stays in view
        self._scroll = QScrollArea(); self._scroll.setObjectName("DialogScroll"); self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._host = QWidget(); self._host.setObjectName("DialogHost")
        v = QVBoxLayout(self._host); v.setContentsMargins(0, 0, 8, 0); v.setSpacing(10)
        self._scroll.setWidget(self._host)
        outer.addWidget(self._scroll, 1)
        from .logo import logo_pixmap
        top = QHBoxLayout(); top.setSpacing(14)
        lg = QLabel(); lg.setPixmap(logo_pixmap(64)); lg.setFixedSize(64, 64)
        top.addWidget(lg)
        h = QLabel("LabelKita"); h.setObjectName("DialogHeading")
        top.addWidget(h); top.addStretch()
        v.addLayout(top)
        meaning = QLabel("LabelKita means \"our label\": one label for every patient, whatever their language "
                         "or ability.")
        meaning.setWordWrap(True); v.addWidget(meaning)
        ver = QLabel(f"Version {__version__}"); ver.setObjectName("Muted"); v.addWidget(ver)
        body = QLabel("Works offline. Patient details never leave this computer. 'Check for updates' only "
                      "downloads the phrase list, pictograms and new app versions.")
        body.setWordWrap(True); v.addWidget(body)
        n = len(table.local_entries())
        v.addWidget(QLabel(f"Phrases added on this computer: {n}"))
        row = QHBoxLayout()
        self.update_button = QPushButton("Check for updates")
        self.update_button.clicked.connect(self.start_check)
        self.export_button = QPushButton("Export my additions…")
        self.export_button.clicked.connect(lambda: self.export_additions())
        self.update_button.setObjectName("PrimarySmall")
        self.export_button.hide()  # exporting lives in Contribute now
        row.addWidget(self.update_button); row.addStretch()
        v.addLayout(row)
        self.status = QLabel(""); self.status.setObjectName("UpdateStatus")
        self.status.setWordWrap(True); self.status.hide()
        v.addWidget(self.status)
        self._app_url = None
        self.app_button = QPushButton("Download new app version")
        self.app_button.hide()
        self.app_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(self._app_url)))
        v.addWidget(self.app_button)
        v.addStretch()
        close = QPushButton("Close"); close.clicked.connect(self.accept)
        outer.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        self._grow_to_fit()

    def start_check(self) -> None:
        """Check in the background so the window doesn't freeze while GitHub answers."""
        self.update_button.setEnabled(False)
        self.update_button.setText("Checking…")
        self._set_status("Checking GitHub for a newer phrase list and app version…")
        self.app_button.hide()
        done = _Done(self)
        done.finished.connect(self._show_result)
        threading.Thread(target=lambda: self._emit(done), daemon=True).start()

    def _emit(self, done: "_Done") -> None:
        result = self._run_check()
        try:
            done.finished.emit(result)
        except RuntimeError:  # the dialog was closed while checking
            pass

    def check_updates(self) -> None:
        """Same as the button, but waits for the answer (used by tests)."""
        self._show_result(self._run_check())

    def _run_check(self) -> tuple[str, str, str | None, bool]:
        """(kind, message, app download url, phrase data updated). No screen work here."""
        try:
            info = check_for_update(__version__, fetch=self._fetch)
            if info is None:
                return "ok", f"You have the latest version ({__version__}).", None, False
            msg = f"Version {info.version} is available. {info.notes}".strip()
            updated = False
            if info.data_zip_url:
                apply_data_update(download(info.data_zip_url, fetch=self._fetch), user_dir() / "data")
                updated = True
                msg += "\nThe phrase list and pictograms have been updated."
            if info.app_zip_url:
                msg += "\nDownload the new app version, unzip it and use it in place of this one."
            return "ok", msg, info.app_zip_url, updated
        except UpdateError as e:
            return "error", f"Update check failed. {e}", None, False
        except Exception as e:  # never leave the dialog stuck on "Checking…"
            return "error", f"Update check failed ({type(e).__name__}: {e}). Nothing was changed.", None, False

    def _show_result(self, result) -> None:
        kind, msg, app_url, updated = result
        self.update_button.setEnabled(True)
        self.update_button.setText("Check for updates")
        if updated:
            self._on_updated()
        if app_url:
            self._app_url = app_url
            self.app_button.show()
        self._set_status(msg, kind)

    def _set_status(self, text: str, kind: str = "") -> None:
        self.status.setText(text)
        self.status.setVisible(bool(text))
        self.status.setProperty("kind", kind)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self._grow_to_fit()

    def _grow_to_fit(self) -> None:
        """Long messages wrap onto more lines; make the dialog tall enough to show all of them, as far as
        the screen allows (beyond that the text scrolls)."""
        from .screenfit import resize_within_screen
        width = max(self.width(), self.minimumWidth())
        inner = self._host.layout()
        inner.activate()
        host_w = width - 48 - 8
        host_h = inner.totalHeightForWidth(host_w) if inner.hasHeightForWidth() else inner.totalSizeHint().height()
        need = host_h + 40 + 10 + self.layout().itemAt(1).sizeHint().height() + 4
        if need > self.height() or self.width() < width:
            resize_within_screen(self, width, max(need, self.height()))

    def export_additions(self, dest: Path | None = None) -> None:
        if dest is None:
            path, _ = QFileDialog.getSaveFileName(self, "Export my additions", "my-phrase-additions.csv",
                                                  "CSV files (*.csv)")
            if not path:
                return
            dest = Path(path)
        n = self._table.export_local(dest)
        self._set_status(f"{n} phrase(s) saved to {dest}. Send this file to the phrase list keeper.", "ok")
