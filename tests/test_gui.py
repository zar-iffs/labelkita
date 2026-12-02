import shutil

import pytest

from labelmod.gui.main_window import MainWindow
from labelmod.model import Language, Layout
from labelmod.phrases import PhraseTable
from conftest import FIX


@pytest.fixture
def win(qtbot, tmp_path):
    shutil.copy(FIX / "phrases-test.csv", tmp_path / "master.csv")
    table = PhraseTable.load(tmp_path / "master.csv", tmp_path / "local.csv")
    w = MainWindow(table, tmp_path / "settings.json")
    qtbot.addWidget(w)
    return w


def test_opening_sample_shows_three_previews(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    assert win.preview_count() == 3
    assert win.print_button.isEnabled()


def test_low_vision_shows_six(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    assert win.preview_count() == 6


def test_unknown_semai_phrase_opens_dialog_and_filling_it_enables_print(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.SEMAI, Layout.STANDARD)
    assert not win.print_button.isEnabled()
    d = win.unknown_dialog
    assert d is not None and d.isVisible()
    assert sorted(k for _, k in d.items()) == ["gastrik", "pada waktu malam"]
    assert not d.ok_button.isEnabled()
    for i in range(len(d.items())):
        d.set_translation(i, f"sem-{i}")
    assert not d.ok_button.isEnabled()  # name still needed
    d.name_edit.setText("Pharmacist A")
    assert d.ok_button.isEnabled()
    d.accept()
    assert win.preview_count() == 3 and win.print_button.isEnabled()
    assert win.unverified_banner.isVisible() or not win.isVisible()
    assert win.unverified_banner.text()
    e = win.table.resolve("indication", "gastrik", Language.SEMAI)
    assert e.sem in ("sem-0", "sem-1") and e.zh == "胃病" and e.added_by == "Pharmacist A" and e.source == "local"


def test_cancelling_unknown_dialog_keeps_print_disabled(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.SEMAI, Layout.STANDARD)
    win.unknown_dialog.reject()
    assert not win.print_button.isEnabled() and win.preview_count() == 0
    assert "translation" in win.message.text()


def test_read_error_shows_message_and_print_disabled(win, tmp_path):
    bad = tmp_path / "bad.pdf"; bad.write_text("nope")
    win.open_pdf(bad)
    assert "not a readable PDF" in win.message.text()
    assert not win.print_button.isEnabled() and win.preview_count() == 0


def test_closing_document_clears_patient_data(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    win.close_document()
    assert win.preview_count() == 0 and not win.print_button.isEnabled()
    assert win._labels == [] and win._placed == []


def test_does_not_fit_blocks_print(win, monkeypatch):
    from labelmod import gui
    from labelmod.layout import DoesNotFit

    def boom(c, size):
        raise DoesNotFit("drug")
    monkeypatch.setattr("labelmod.gui.main_window.layout_label", boom)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    assert "too long" in win.message.text() and not win.print_button.isEnabled()


def test_print_sends_every_label(win, monkeypatch, tmp_path):
    from PySide6.QtPrintSupport import QPrinter
    import pdfplumber
    out = tmp_path / "printed.pdf"
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(out))
    monkeypatch.setattr(win, "choose_printer", lambda: printer)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    win.print_labels()
    with pdfplumber.open(out) as p:
        assert len(p.pages) == 6 and round(p.pages[0].width) == 255


def test_label_size_setting_is_remembered(win, qtbot, tmp_path):
    from labelmod.layout import LabelSize
    win.set_label_size(LabelSize.FISICIEN_80x60)
    table = PhraseTable.load(tmp_path / "master.csv", tmp_path / "local.csv")
    w2 = MainWindow(table, tmp_path / "settings.json"); qtbot.addWidget(w2)
    assert w2.label_size is LabelSize.FISICIEN_80x60
    assert "ALI" not in (tmp_path / "settings.json").read_text()


def test_previews_are_full_size_and_old_ones_removed(win):
    from PySide6.QtWidgets import QLabel
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    labels = [l for l in win._preview_host.findChildren(QLabel) if l.pixmap() and not l.pixmap().isNull()]
    assert len(labels) == 6
    for l in labels:
        assert l.minimumSize() == l.pixmap().size()


def test_dialog_refuses_template_without_placeholders(win, tmp_path):        # review #3
    from labelmod.gui.unknown_phrases_dialog import UnknownPhrasesDialog
    d = UnknownPhrasesDialog([("template", "dose_line", Language.SEMAI)], win.table, win)
    d.name_edit.setText("A")
    d.set_translation(0, "{dose} {unit}")
    assert not d.ok_button.isEnabled()
    d.set_translation(0, "{dose} {unit} x{tpd}")
    assert d.ok_button.isEnabled()


def test_unknown_wording_with_patient_details_is_not_saved(win, tmp_path, make_pdf):   # review #6
    from dataclasses import replace
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win._labels = [replace(win._labels[0], instruction_lines=["Sapu pada kaki ALI BIN CONTOH"])]
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    d = win.unknown_dialog
    d.set_translation(0, "x"); d.name_edit.setText("A")
    d.accept()
    assert win.table.local_entries() == []
    assert "patient" in win.message.text().lower()
    assert not (tmp_path / "local.csv").exists() or "ALI" not in (tmp_path / "local.csv").read_text()


def test_unexpected_error_in_rebuild_shows_message(win, monkeypatch):        # review #4
    def boom(*a):
        raise KeyError("x")
    monkeypatch.setattr("labelmod.gui.main_window.build_labels", boom)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    assert "went wrong" in win.message.text() and not win.print_button.isEnabled()
