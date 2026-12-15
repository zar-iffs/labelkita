"""Keep dialogs inside the screen, also on small laptops with Windows text scaling at 125-150%."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QWidget

MARGIN = 40  # room for the title bar and the taskbar edge


def resize_within_screen(dialog: QWidget, width: int, height: int) -> None:
    """Resize to (width, height), but never larger than the screen the dialog opens on."""
    parent = dialog.parentWidget()
    screen = (parent.screen() if parent is not None else None) or QApplication.primaryScreen()
    if screen is not None:
        avail = screen.availableGeometry()
        width = min(width, avail.width() - MARGIN)
        height = min(height, avail.height() - MARGIN)
    dialog.resize(width, height)
