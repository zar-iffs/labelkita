"""LabelKita 2.0 window: set-up, empty, labels, ticking, settings and the one-PDF rules."""
from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel

from labelkita import usp
from labelkita.layout import LabelSize
from labelkita.phrases import MASTER_PATH, PhraseTable
from labelkita2.gui import style
from labelkita2.gui.main_window import NOT_PDF, ONE_PDF, MainWindow
from labelkita2.settings import Settings

from labelkita2_helpers import install_stand_ins

FIX = Path(__file__).parent / "fixtures" / "phis-real-anon-5-meds.pdf"


@pytest.fixture
def home(tmp_path, monkeypatch, qapp):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    style.apply(qapp, "glass")
    return tmp_path / "home"


def _win(qtbot, home):
    w = MainWindow(PhraseTable.load(MASTER_PATH, None), Settings(home / "settings.json"))
    qtbot.addWidget(w)
    w.resize(1366, 760); w.show()
    return w


def _flags(w):
    return [f for c in w.cards for f in c.flags if not f.isHidden()]


def test_setup_until_usp_is_imported(qtbot, home):
    w = _win(qtbot, home)
    assert w.page() == "setup"
    install_stand_ins()
    w._show_page()
    assert w.page() == "empty"


def test_opening_the_real_layout_shows_ten_ticked_labels(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    assert w.page() == "labels"
    assert len(w.cards) == 5 and len(w.selected_labels()) == 10
    assert w.print_button.isEnabled() and w.print_button.text().strip() == "Print 10 labels"
    assert any("SELEPAS makan" in f.text() for f in _flags(w))


def test_unticking_everything_disables_print(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    w._toggle_all()
    assert w.selected_labels() == []
    assert not w.print_button.isEnabled() and w.print_button.text().strip() == "Print labels"
    w._toggle_all()
    assert len(w.selected_labels()) == 10


def test_label_size_setting_rebuilds(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    w.settings.label_size = LabelSize.FISICIEN_80x60
    w.apply_settings()
    assert all(p.size is LabelSize.FISICIEN_80x60 for p in w.selected_labels())
    assert Settings(home / "settings.json").label_size is LabelSize.FISICIEN_80x60


def test_one_pdf_rules(qtbot, home, tmp_path):
    install_stand_ins()
    w = _win(qtbot, home)
    w.drop_files(["a.pdf", "b.pdf"])
    assert w.message.text() == ONE_PDF
    w.drop_files(["notes.txt"])
    assert w.message.text() == NOT_PDF


def test_usp_removed_goes_back_to_setup(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    usp.remove()
    w.rebuild()
    assert w.page() == "setup" and w.selected_labels() == []


def test_label_too_full_prints_nothing(qtbot, home, monkeypatch):
    install_stand_ins()
    from labelkita.layout import DoesNotFit
    import labelkita2.gui.main_window as mw

    def too_full(*a, **k):
        raise DoesNotFit("dose")
    monkeypatch.setattr(mw, "build_medicines", too_full)
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    assert w.page() == "empty" and w.selected_labels() == []
    assert w.message.property("kind") == "error" and "Nothing will be printed" in w.message.text()


def test_close_document_clears_patient_details(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    w.open_pdf(FIX)
    w.close_document()
    assert w._labels == [] and w.cards == [] and w.page() == "empty"


def test_dialogs_open(qtbot, home):
    install_stand_ins()
    w = _win(qtbot, home)
    for d in (w.settings_dialog(), w.about_dialog()):
        qtbot.addWidget(d); d.show(); d.close()
    from labelkita2.gui.help_dialog import HelpDialog
    h = HelpDialog(w); qtbot.addWidget(h); h.show(); h.close()
