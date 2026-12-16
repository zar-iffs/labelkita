"""No text may be cut off anywhere in the app (Zar, 2026-12-15, after "I accept, choose the zip" was cut off
in v0.1.3). The release workflow runs these tests before it publishes anything."""
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from labelkita.gui import fitcheck, theme

ROOT = Path(__file__).resolve().parents[1]
SCREENS = ["1280x720", "1366x768", "1600x900", "1920x1080"]
SCALES = ["1", "1.25", "1.5", "1.75", "2"]  # Windows display scaling 100% to 200%


@pytest.mark.parametrize("skin", list(theme.SKINS))
def test_no_state_in_the_stylesheet_changes_text_size(skin):
    # the root cause in v0.1.3: QDialog QPushButton:default { font-weight: 700 } drew the default button's
    # text bold, but Qt had sized the button for normal text
    assert fitcheck.stylesheet_state_problems(theme.stylesheet(skin)) == []


def test_state_check_catches_the_v013_bold_default_button():
    qss = "QDialog QPushButton:default { background: blue; font-weight: 700; }"
    assert fitcheck.stylesheet_state_problems(qss)
    assert not fitcheck.stylesheet_state_problems("QScrollBar:vertical { margin: 4px; }")


def test_checker_finds_a_button_too_narrow_for_its_text(qtbot):
    w = QWidget(); qtbot.addWidget(w)
    b = QPushButton("I accept, choose the zip", w); b.setGeometry(0, 0, 60, 30)
    w.resize(200, 100); w.show()
    assert any("I accept" in p for p in fitcheck.problems(w))


def test_checker_finds_a_label_cut_by_its_panel(qtbot):
    w = QWidget(); qtbot.addWidget(w)
    panel = QWidget(w); panel.setGeometry(0, 0, 80, 40)
    QLabel("Hearing impaired", panel).move(40, 0)
    w.resize(300, 100); w.show()
    assert any("only" in p and "Hearing impaired" in p for p in fitcheck.problems(w))


def test_checker_finds_a_panel_scrolled_sideways(qtbot):
    w = QWidget(); qtbot.addWidget(w)
    v = QVBoxLayout(w)
    sa = QScrollArea(); v.addWidget(sa)
    from PySide6.QtCore import Qt
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    inner = QLabel("Label size " * 20); sa.setWidget(inner)
    w.resize(200, 120); w.show(); qtbot.wait(10)
    sa.horizontalScrollBar().setValue(30)
    assert any("sideways" in p for p in fitcheck.problems(w))


def test_checker_passes_text_that_fits(qtbot):
    w = QWidget(); qtbot.addWidget(w)
    v = QVBoxLayout(w)
    v.addWidget(QLabel("Ready to print")); v.addWidget(QPushButton("Cancel"))
    w.show(); qtbot.wait(10)
    assert fitcheck.problems(w) == []


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("screen", SCREENS)
def test_every_window_and_dialog_fits(screen, scale):
    """Main window (every language, layout, label size and message), Import USP pictograms, Help,
    Contribute, About (every update result), new wording dialog: both skins, on each screen and scaling."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_ui_fit.py"), "--screen", screen,
                        "--scale", scale], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, "Text is cut off:\n" + r.stdout[-6000:] + r.stderr[-2000:]


def test_checker_counts_the_windows_title_bar(qtbot):
    # v0.1.6: Import USP was 448 tall on a 464 screen, "fitted", and its buttons went under the taskbar
    w = QWidget(); qtbot.addWidget(w); w.setWindowTitle("Tall dialog")
    w.show()
    avail = w.screen().availableGeometry()
    w.resize(200, avail.height() - fitcheck.TITLE_BAR // 2); qtbot.wait(10)
    assert any("title bar" in p for p in fitcheck.problems(w))
    w.resize(200, avail.height() - fitcheck.TITLE_BAR - 4); qtbot.wait(10)
    assert not any("title bar" in p for p in fitcheck.problems(w))


def test_usp_notice_fits_a_short_screen_and_keeps_its_buttons(qtbot):
    from labelkita.gui.usp_notice_dialog import UspNoticeDialog
    url = "https://www.usp.org/health-quality-safety/usp-pictograms"
    d = UspNoticeDialog(("Step one. " * 40 + url + "\n") * 6, url); qtbot.addWidget(d)
    d.show(); qtbot.wait(10)
    avail = d.screen().availableGeometry()
    assert d.height() + fitcheck.TITLE_BAR <= avail.height()
    assert d.accept_button.isVisible() and d.accept_button.mapTo(d, d.accept_button.rect().bottomLeft()).y() <= d.height()
    assert fitcheck.problems(d) == []
