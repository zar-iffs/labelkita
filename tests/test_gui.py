import shutil

import pytest

from labelkita.gui.main_window import MainWindow
from labelkita.model import Language, Layout
from labelkita.phrases import PhraseTable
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
    assert sorted(k for _, k in d.items()) == ["Gastrik", "pada waktu malam"]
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
    from labelkita import gui
    from labelkita.layout import DoesNotFit

    def boom(c, size):
        raise DoesNotFit("drug")
    monkeypatch.setattr("labelkita.gui.main_window.layout_labels", boom)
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
    from labelkita.layout import LabelSize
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
    from labelkita.gui.unknown_phrases_dialog import UnknownPhrasesDialog
    d = UnknownPhrasesDialog([("template", "dose_line", Language.SEMAI)], win.table, win)
    d.name_edit.setText("A")
    d.set_translation(0, "{dose} {unit}")
    assert not d.ok_button.isEnabled()
    d.set_translation(0, "{dose} {unit} x{tpd}")
    assert d.ok_button.isEnabled()


def test_unknown_wording_with_patient_details_is_not_saved(win, tmp_path, make_pdf):   # review #6
    from dataclasses import replace
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win._labels = [replace(win._labels[0], dose_line="Sapu pada kaki ALI BIN CONTOH")]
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
    monkeypatch.setattr("labelkita.gui.main_window.build_labels", boom)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    assert "went wrong" in win.message.text() and not win.print_button.isEnabled()


def test_malay_is_not_offered_as_a_language(win):
    from labelkita.gui.main_window import LANGS
    assert Language.MALAY not in [l for l, *_ in LANGS]
    assert win.lang_box.currentData() is Language.CHINESE


def _drop(win, paths):
    from PySide6.QtCore import QMimeData, QPointF, QUrl, Qt
    from PySide6.QtGui import QDropEvent
    md = QMimeData()
    md.setUrls([QUrl.fromLocalFile(str(p)) for p in paths])
    ev = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton,
                    Qt.KeyboardModifier.NoModifier)
    win.dropEvent(ev)


def test_drop_one_pdf_opens_it(win):
    _drop(win, [FIX / "sample-3-meds.pdf"])
    assert win.preview_count() == 3


def test_drop_two_files_is_refused(win, tmp_path):
    other = tmp_path / "b.pdf"; shutil.copy(FIX / "sample-3-meds.pdf", other)
    _drop(win, [FIX / "sample-3-meds.pdf", other])
    assert win.preview_count() == 0 and win._labels == []
    assert "one" in win.message.text().lower()


def test_drop_two_files_keeps_current_document(win, tmp_path):
    _drop(win, [FIX / "sample-3-meds.pdf"])
    other = tmp_path / "b.pdf"; shutil.copy(FIX / "sample-3-meds.pdf", other)
    _drop(win, [FIX / "sample-3-meds.pdf", other])
    assert win.preview_count() == 3  # nothing replaced


def test_drop_non_pdf_is_refused(win, tmp_path):
    f = tmp_path / "x.txt"; f.write_text("x")
    _drop(win, [f])
    assert win._labels == [] and "pdf" in win.message.text().lower()


def test_header_has_icon_buttons(win):
    for b in (win.help_button, win.contribute_button, win.about_button):
        assert b.text() == "" and not b.icon().isNull() and b.toolTip()


def test_help_dialog_has_how_it_works_and_faq(win, qtbot):
    from labelkita.gui.help_dialog import HelpDialog
    d = HelpDialog(win); qtbot.addWidget(d)
    text = d.all_text()
    assert "How this works" in text and "FAQ" in text and "MyPhIS" in text and "verified" in text


def test_contribute_add_word(win, qtbot):
    from labelkita.gui.contribute_dialog import ContributeDialog
    d = ContributeDialog(win.table, win); qtbot.addWidget(d)
    d.kind_box.setCurrentIndex([k for k, _ in d.KINDS].index("phrase"))
    d.key_edit.setText("sebelum tidur")
    d.zh_edit.setText("睡前服用")
    d.picto_edit.setText("night")
    assert not d.save_word_button.isEnabled()
    d.name_edit.setText("Pharmacist A")
    assert d.save_word_button.isEnabled()
    d.save_word()
    e = win.table.resolve("phrase", "sebelum tidur", Language.CHINESE)
    assert e.zh == "睡前服用" and e.pictograms == ["night"] and e.source == "local" and not e.verified


def test_contribute_add_pictogram_and_export(win, qtbot, tmp_path, monkeypatch):
    import zipfile
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    from labelkita.gui.contribute_dialog import ContributeDialog
    from labelkita.render import pictogram_path
    svg = tmp_path / "With Water!.svg"
    svg.write_text("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'><circle cx='5' cy='5' r='4'/></svg>")
    d = ContributeDialog(win.table, win); qtbot.addWidget(d)
    name = d.add_pictogram(svg)
    assert name == "with_water" and pictogram_path("with_water") is not None
    bad = tmp_path / "bad.svg"; bad.write_text("not svg")
    assert d.add_pictogram(bad) is None and "not a valid" in d.status.text()
    d.name_edit.setText("A"); d.key_edit.setText("dengan air"); d.zh_edit.setText("用水送服"); d.save_word()
    out = tmp_path / "contrib.zip"
    d.export(out)
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist()) == {"local_phrases.csv", "pictograms/with_water.svg"}
        assert "dengan air" in z.read("local_phrases.csv").decode("utf-8")


def _pdf_printer(tmp_path, monkeypatch, win):
    from PySide6.QtPrintSupport import QPrinter
    out = tmp_path / "printed.pdf"
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(out))
    monkeypatch.setattr(win, "choose_printer", lambda: printer)
    return out


def test_every_label_has_a_tick_box_ticked_by_default(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    assert len(win.tick_boxes) == 6 and all(b.isChecked() for b in win.tick_boxes)
    assert "6" in win.print_button.text()


def test_print_only_ticked_labels(win, monkeypatch, tmp_path):
    import pdfplumber
    out = _pdf_printer(tmp_path, monkeypatch, win)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    win.tick_boxes[1].setChecked(False)
    assert "2" in win.print_button.text()
    win.print_labels()
    with pdfplumber.open(out) as p:
        assert len(p.pages) == 2
        text = " ".join(pg.extract_text() for pg in p.pages)
    assert "Simvastatin" not in text and "Metformin" in text and "Omeprazole" in text


def test_nothing_ticked_disables_print(win):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    for b in win.tick_boxes:
        b.setChecked(False)
    assert not win.print_button.isEnabled()
    win.select_all(True)
    assert win.print_button.isEnabled() and all(b.isChecked() for b in win.tick_boxes)


def test_app_logo_is_used(win):
    from labelkita.gui.logo import LOGO_SVG, logo_pixmap
    assert LOGO_SVG.exists()
    assert not win.windowIcon().isNull()
    assert not logo_pixmap(64).isNull()


def test_light_glass_is_the_default_skin(win):
    assert win.skin == "glass"
    assert "#BCD6FF" in win.styleSheet()


def test_skin_button_switches_to_dark_and_is_remembered(win, qtbot, tmp_path):
    from labelkita.gui import theme
    win.skin_button.click()
    assert win.skin == "dark" and "#0E1433" in win.styleSheet()
    table = PhraseTable.load(tmp_path / "master.csv", tmp_path / "local.csv")
    w2 = MainWindow(table, tmp_path / "settings.json"); qtbot.addWidget(w2)
    assert w2.skin == "dark"
    w2.skin_button.click()
    assert w2.skin == "glass"
    theme.set_current("glass")


def test_skin_switch_keeps_ticks_and_does_not_change_printed_labels(win, tmp_path):
    from labelkita.render import render_preview
    from labelkita.gui import theme
    win.open_pdf(FIX / "sample-3-meds.pdf")
    before = [render_preview(p, 150) for p in win._placed]
    win.tick_boxes[1].setChecked(False)
    win.toggle_skin()
    try:
        assert [b.isChecked() for b in win.tick_boxes] == [True, False, True]
        assert [render_preview(p, 150) for p in win._placed] == before
    finally:
        theme.set_current("glass")


def test_every_skin_fills_every_colour():
    from labelkita.gui import theme
    for name in theme.SKINS:
        css = theme.stylesheet(name)
        assert "{" in css and "CHECK_ICON" not in css


def test_small_screen_opens_maximised(win, monkeypatch):
    from PySide6.QtCore import QRect
    from labelkita.gui import main_window as mw
    monkeypatch.setattr(mw.MainWindow, "screen", lambda self: type("S", (), {"availableGeometry": lambda s: QRect(0, 0, 1280, 680)})())
    assert win.fit_to_screen() is True


def test_large_screen_window_fits_inside_it(win, monkeypatch):
    from PySide6.QtCore import QRect
    from labelkita.gui import main_window as mw
    monkeypatch.setattr(mw.MainWindow, "screen", lambda self: type("S", (), {"availableGeometry": lambda s: QRect(0, 0, 1536, 824)})())
    assert win.fit_to_screen() is False
    assert win.width() <= 1536 - 48 and win.height() <= 824 - 48


@pytest.mark.parametrize("size", [(860, 560), (1280, 680), (1536, 824)])
def test_print_button_stays_visible_and_previews_fit(win, qtbot, size):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    win.resize(*size); win.show(); qtbot.wait(50)
    btn = win.print_button
    bottom = btn.mapTo(win, btn.rect().bottomLeft()).y()
    assert btn.isVisible() and bottom <= win.height()
    vw = win._scroll.viewport().width()
    for c in win._cards:
        assert c.preview_label.width() <= vw


# --- nothing cut off; messages don't stay on screen ------------------------------------------

def _fits(label):
    return label.width() >= label.fontMetrics().horizontalAdvance(label.text())


@pytest.mark.parametrize("width", [240, 300, 400])
def test_option_cards_never_cut_their_words(qtbot, width):
    from PySide6.QtWidgets import QWidget, QVBoxLayout
    from labelkita.gui import theme
    from labelkita.gui.main_window import LAYOUTS, OptionCard, OptionGroup
    host = QWidget(); host.setStyleSheet(theme.stylesheet())
    QVBoxLayout(host).addWidget(OptionGroup(LAYOUTS))
    qtbot.addWidget(host)
    host.setFixedWidth(width); host.show(); qtbot.wait(30)
    cards = host.findChildren(OptionCard)
    assert len({c.stacked for c in cards}) == 1  # all cards in a group line up the same way
    for c in cards:
        assert _fits(c.title_label) and _fits(c.sub_label), (c.title_label.text(), c.width())
        assert c.height() >= c.sizeHint().height()


def test_hearing_option_fits_on_one_line_in_the_sidebar(win, qtbot):
    from labelkita.gui.main_window import OptionCard
    win.resize(1366, 728); win.show(); qtbot.wait(30)
    cards = win.layout_box.findChildren(OptionCard)
    assert cards and not any(c.stacked for c in cards)


def test_ready_message_goes_away_by_itself(win, qtbot, monkeypatch):
    from labelkita.gui.main_window import Toast
    monkeypatch.setattr(Toast, "OK_SECONDS", 0.05)
    win.show()
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    assert win.toast.isVisible() and "Ready to print" in win.message.text()
    qtbot.waitUntil(lambda: not win.toast.isVisible(), timeout=2000)


def test_problems_stay_until_closed(win, qtbot, monkeypatch, tmp_path):
    from labelkita.gui.main_window import Toast
    monkeypatch.setattr(Toast, "OK_SECONDS", 0.05)
    win.show()
    bad = tmp_path / "bad.pdf"; bad.write_bytes(b"not a pdf")
    win.open_pdf(bad)
    qtbot.wait(150)
    assert win.toast.isVisible() and win.message.property("kind") == "error"
    win.toast.close_button.click()
    assert not win.toast.isVisible()


def test_status_message_never_covers_a_control(win, qtbot):
    """Zar 2026-12-15: the "Ready to print" message covered the Pictograms switch. It now sits in the
    preview panel's layout, under its heading, and covers nothing."""
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QAbstractButton
    win.resize(1280, 680); win.show()
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    qtbot.wait(30)
    assert win.toast.isVisible() and "Ready to print" in win.message.text()
    assert not win._side.isAncestorOf(win.toast)
    toast = QRect(win.toast.mapTo(win, win.toast.rect().topLeft()), win.toast.size())
    for b in win.findChildren(QAbstractButton):
        if b.isVisible() and not win.toast.isAncestorOf(b):
            r = QRect(b.mapTo(win, b.rect().topLeft()), b.size())
            assert not toast.intersects(r), b.text() or b.objectName()


@pytest.mark.parametrize("size", [(860, 560), (1366, 728)])
def test_header_and_preview_title_not_cut(win, qtbot, size):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    win.resize(*size); win.show(); qtbot.wait(30)
    assert _fits(win.subtitle) and _fits(win.preview_meta)
    if win.badge.isVisible():
        assert _fits(win.badge)
