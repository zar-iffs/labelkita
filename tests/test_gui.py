import shutil

import pytest
from PySide6.QtCore import Qt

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

    def boom(c, size, *a):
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


def test_contribute_export_skips_what_the_main_list_has(win, qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    from labelkita.gui.contribute_dialog import ContributeDialog
    from labelkita.render import PICTOGRAM_DIR
    shipped = next(PICTOGRAM_DIR.glob("*.svg"))
    copy = tmp_path / shipped.name; copy.write_bytes(shipped.read_bytes())
    d = ContributeDialog(win.table, win); qtbot.addWidget(d)
    d.add_pictogram(copy)                      # same picture as the shipped one
    out = tmp_path / "contrib.zip"
    d.export(out)
    assert not out.exists() and "Nothing to export" in d.status.text()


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
    assert "#E3E9F8" in win.styleSheet()


def test_skin_button_switches_to_dark_and_is_remembered(win, qtbot, tmp_path):
    from labelkita.gui import theme
    win.skin_button.click()
    assert win.skin == "dark" and "#0C0F20" in win.styleSheet()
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


@pytest.mark.parametrize("size, folded", [((1366, 720), False), ((1280, 672), False), ((1093, 566), True)])
def test_sidebar_fits_without_scrolling(win, qtbot, size, folded):
    """Zar 2026-12-16: every sidebar control in view without scrolling. Short windows (1366 x 768 at 125%
    and 150%) fold the label options into one line instead."""
    win.resize(*size); win.show()
    win.open_pdf(FIX / "sample-3-meds.pdf")
    qtbot.wait(60)
    assert win._side_scroll.verticalScrollBar().maximum() == 0
    assert win.print_button.isVisible()
    assert win.options_rows.isVisible() is not folded
    assert win.options_summary.isVisible() is folded


@pytest.mark.parametrize("size", [(1600, 860), (1280, 672), (1093, 566)])
def test_a_message_never_changes_the_sidebar(win, qtbot, size):
    """A message uses the spare room above Print, or shows under "Check and print" when there is none; the
    sidebar stays exactly as it was without it, so nothing folds or jumps when a message comes and goes."""
    win.resize(*size); win.show(); qtbot.wait(30)
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.toast.hide(); qtbot.wait(30)
    level = win._compact
    win._status("Can't use this PDF: line 7 on label 2 isn't recognised, so the whole PDF was refused. "
                "Use the MyPhIS label for this patient.", "error")
    qtbot.wait(30)
    assert win._compact == level
    assert win._side_scroll.verticalScrollBar().maximum() == 0
    assert win.toast.isVisible()


def test_label_options_fold_and_open(win, qtbot):
    from labelkita.layout import LabelSize
    win.resize(1093, 566); win.show(); qtbot.wait(60)
    assert not win.options_rows.isVisible() and "9 × 6 cm" in win.options_summary_text.text()
    win.options_toggle.click(); qtbot.wait(30)
    assert win.options_rows.isVisible() and win.options_toggle.text() == "Done"
    win.size_box._group.button(1).click()
    assert win.label_size is LabelSize.FISICIEN_80x60 and "FiSiCien" in win.options_summary_text.text()
    win.options_toggle.click(); qtbot.wait(30)
    assert not win.options_rows.isVisible()


def test_label_size_is_the_last_option(win):
    """Zar 2026-12-16: label size comes last in the sidebar."""
    grid = win.options_rows.layout()
    rows = {grid.getItemPosition(grid.indexOf(b))[0]: b for b in (win.picto_box, win.tag_box, win.size_box)}
    assert rows[max(rows)] is win.size_box


def test_layout_tiles_never_cut_their_words(win, qtbot):
    from labelkita.gui.main_window import OptionTile
    win.resize(1366, 720); win.show(); qtbot.wait(30)
    for t in win.layout_box.findChildren(OptionTile) + win.lang_box.findChildren(OptionTile):
        for lab in (t.title_label, t.sub_label):
            if lab is not None and lab.isVisible():
                widest = max(lab.fontMetrics().horizontalAdvance(x) for x in lab.text().split("\n"))
                assert lab.width() >= widest, lab.text()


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
    """Zar 2026-12-15: the "Ready to print" message covered the Pictograms switch. Since 2026-12-16 it sits
    in the sidebar's layout just above Print (Zar: use the sidebar's spare room), covers nothing, and the
    sidebar still fits without scrolling."""
    from PySide6.QtCore import QRect
    from PySide6.QtWidgets import QAbstractButton
    win.resize(1600, 860); win.show()
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    qtbot.wait(30)
    assert win.toast.isVisible() and "Ready to print" in win.message.text()
    assert win._side.isAncestorOf(win.toast) and not win._side_scroll.isAncestorOf(win.toast)
    assert win.toast.geometry().bottom() < win.print_button.geometry().top()
    qtbot.wait(30)
    assert win._side_scroll.verticalScrollBar().maximum() == 0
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


# --- preview zoom (display only) ---------------------------------------------------------------

def _shown(win, lang=Language.CHINESE, layout=Layout.STANDARD):
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(lang, layout)


def test_zoom_bar_appears_with_labels_and_starts_at_fit(win, qtbot):
    win.resize(1320, 860); win.show(); qtbot.wait(30)
    assert not win.zoom_bar.isVisible()
    _shown(win); qtbot.wait(30)
    assert win.zoom_bar.isVisible() and win.zoom_fit_button.isChecked()
    assert win.zoom_label.text() == f"{win.zoom_percent()}%"
    win.close_document()
    assert not win.zoom_bar.isVisible()


def test_zoom_buttons_step_through_levels_and_fit_returns(win, qtbot):
    from labelkita.gui.main_window import ZOOM_STEPS
    win.resize(1320, 860); win.show(); _shown(win); qtbot.wait(30)
    fit = win.zoom_percent()
    w0 = win._cards[0].preview_label.width()
    win.zoom_in_button.click()
    assert win.zoom_percent() == min(z for z in ZOOM_STEPS if z > fit)
    assert not win.zoom_fit_button.isChecked() and win.zoom_label.text() == f"{win.zoom_percent()}%"
    assert win._cards[0].preview_label.width() > w0
    win.zoom_out_button.click(); win.zoom_out_button.click()
    assert win.zoom_percent() < fit and win._cards[0].preview_label.width() < w0
    win.zoom_fit_button.click(); qtbot.wait(50)
    assert win.zoom_fit_button.isChecked()
    assert abs(win._cards[0].preview_label.width() - w0) <= 8  # a scroll bar may come or go
    assert win._cards[0].preview_label.width() <= win._scroll.viewport().width()


def test_zoom_100_is_real_label_size_and_limits_hold(win):
    from labelkita.gui.main_window import ZOOM_STEPS
    _shown(win)
    win.set_zoom(100)
    assert abs(win._cards[0].preview_label.width() - 90 / 25.4 * 96) <= 1
    for _ in range(20):
        win.zoom_in()
    assert win.zoom_percent() == ZOOM_STEPS[-1] and not win.zoom_in_button.isEnabled()
    for _ in range(20):
        win.zoom_out()
    assert win.zoom_percent() == ZOOM_STEPS[0] and not win.zoom_out_button.isEnabled()


def test_zoom_keyboard_shortcuts(win, qtbot):
    from PySide6.QtCore import Qt
    win.resize(1320, 860); win.show(); _shown(win)
    win.activateWindow(); qtbot.waitActive(win); qtbot.wait(30)
    fit = win.zoom_percent()
    qtbot.keyClick(win, Qt.Key.Key_Plus, Qt.KeyboardModifier.ControlModifier)
    assert win.zoom_percent() > fit
    qtbot.keyClick(win, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)
    assert win._zoom is None
    qtbot.keyClick(win, Qt.Key.Key_Equal, Qt.KeyboardModifier.ControlModifier)  # + without Shift
    assert win.zoom_percent() > fit
    qtbot.keyClick(win, Qt.Key.Key_0, Qt.KeyboardModifier.ControlModifier)
    qtbot.keyClick(win, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
    assert win.zoom_percent() < fit


def _wheel(widget, dy, ctrl=True):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    pos = QPointF(widget.width() / 2, widget.height() / 2)
    mods = Qt.KeyboardModifier.ControlModifier if ctrl else Qt.KeyboardModifier.NoModifier
    ev = QWheelEvent(pos, widget.mapToGlobal(pos), QPoint(), QPoint(0, dy), Qt.MouseButton.NoButton, mods,
                     Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(widget, ev)


def test_ctrl_wheel_zooms_and_plain_wheel_does_not(win, qtbot):
    win.resize(1320, 860); win.show(); _shown(win); qtbot.wait(30)
    vp = win._scroll.viewport()
    fit = win.zoom_percent()
    _wheel(vp, 120, ctrl=False)
    assert win._zoom is None
    _wheel(vp, 120)
    assert win.zoom_percent() > fit
    up = win.zoom_percent()
    _wheel(vp, 40); _wheel(vp, 40)      # touchpad: small steps add up to one notch
    assert win.zoom_percent() == up
    _wheel(vp, 40)
    assert win.zoom_percent() > up
    _wheel(vp, -120)
    assert win.zoom_percent() == up


def test_zoom_is_remembered(win, qtbot, tmp_path):
    _shown(win)
    win.set_zoom(150)
    table = PhraseTable.load(tmp_path / "master.csv", tmp_path / "local.csv")
    w2 = MainWindow(table, tmp_path / "settings.json"); qtbot.addWidget(w2)
    w2.open_pdf(FIX / "sample-3-meds.pdf")
    assert w2.zoom_percent() == 150 and w2._cards[0].preview_label.width() == win._cards[0].preview_label.width()
    w2.zoom_fit()
    w3 = MainWindow(table, tmp_path / "settings.json"); qtbot.addWidget(w3)
    assert w3._zoom is None


def test_zoomed_preview_is_drawn_sharp_not_stretched(win):
    """Past the 300 dpi drawing, the label is drawn again at the zoomed size instead of being blown up."""
    from labelkita.gui.main_window import PREVIEW_RENDER_DPI
    _shown(win)
    win.set_zoom(400)
    card = win._cards[0]
    pm = card.preview_label.pixmap()
    assert pm.width() > card.preview_image.width()
    assert card.preview_hi.width() >= pm.width()
    assert card.preview_hi.dotsPerMeterX() > round(PREVIEW_RENDER_DPI / 0.0254)


def test_zoom_never_changes_printing_or_ticks(win, monkeypatch, tmp_path):
    from labelkita.gui import main_window as mw
    from labelkita.render import render_pdf_bytes, render_preview
    _shown(win, layout=Layout.LOW_VISION)
    before_png = [render_preview(p, 150) for p in win._placed]
    import re
    stamp = rb"D:\d{14}Z|\d{4}-\d\d-\d\dT[\d:]{8}[+-]\d\d:\d\d|uuid:[0-9a-f-]+|/ID \[[^]]*\]"  # time stamps and ids only
    pdf = lambda: re.sub(stamp, b"", render_pdf_bytes(win._placed, win.label_size))
    before_pdf = pdf()
    win.tick_boxes[2].setChecked(False)
    sent = []
    monkeypatch.setattr(mw, "_print_labels", lambda placed, printer: sent.append(list(placed)))
    monkeypatch.setattr(win, "choose_printer", lambda: object())
    for z in (50, 250, 400, None):
        win.set_zoom(z)
        assert [b.isChecked() for b in win.tick_boxes] == [True, True, False, True, True, True]
        assert [render_preview(p, 150) for p in win._placed] == before_png
        assert pdf() == before_pdf
        win.print_labels()
        assert sent[-1] == [p for i, p in enumerate(win._placed) if i != 2]
    win._cards[0].preview_label.mousePressEvent(None)  # clicking a zoomed label still ticks it
    assert not win.tick_boxes[0].isChecked()


def test_zoom_survives_language_layout_and_skin_changes(win, qtbot):
    from labelkita.gui import theme
    win.resize(1320, 860); win.show(); _shown(win); qtbot.wait(30)
    win.set_zoom(200)
    w = win._cards[0].preview_label.width()
    win.set_choice(Language.TAMIL, Layout.LOW_VISION)
    assert win.zoom_percent() == 200 and win._cards[0].preview_label.width() == w
    win.toggle_skin()
    try:
        assert "ZoomFit" in win.styleSheet() and win.zoom_percent() == 200
    finally:
        theme.set_current("glass")


@pytest.mark.parametrize("size", [(860, 560), (1366, 728)])
def test_zoom_bar_and_meta_not_cut(win, qtbot, size):
    win.resize(*size); win.show(); _shown(win); qtbot.wait(30)
    assert _fits(win.preview_meta) and _fits(win.zoom_label) and _fits(win.zoom_fit_button)
    bar = win.zoom_bar
    right = bar.mapTo(win, bar.rect().topRight()).x()
    assert right <= win.width()


# --- indication tag (2026-12-16) ---

def test_tag_style_defaults_to_outline_and_is_saved(win, qtbot, tmp_path):
    import json
    assert win.tag_style == "outline"
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    assert {p.tag_style for p in win._placed} == {"outline"}
    win.set_tag_style("black")
    assert {p.tag_style for p in win._placed} == {"black"}
    assert json.loads((tmp_path / "settings.json").read_text())["indication_tag"] == "black"
    w2 = MainWindow(win.table, tmp_path / "settings.json"); qtbot.addWidget(w2)
    assert w2.tag_style == "black" and w2.tag_box.currentData() == "black"


def test_print_malay_for_now_covers_missing_indication(win, make_pdf):
    win.open_pdf(make_pdf(indication=["Sakit gigi"]))
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    d = win.unknown_dialog
    assert d.items() == [("indication", "Sakit gigi")] and d.malay_button.isVisibleTo(d)
    d.malay_button.click()
    assert win.preview_count() == 1 and win.print_button.isEnabled()
    assert win.unverified_banner.text() and any(p.unverified for p in win._placed)
    assert ("indication", "Sakit gigi") in [(t.role, t.text) for t in win._placed[0].texts]
    assert "Malay" in win.message.text()


def test_malay_for_now_with_other_missing_phrase_asks_again(win, make_pdf):
    win.open_pdf(make_pdf(indication=["Sakit gigi"], how="Sapu nipis"))
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    d = win.unknown_dialog
    assert ("indication", "Sakit gigi") in d.items() and len(d.items()) == 2
    d.malay_button.click()
    assert win.unknown_dialog is not d and win.unknown_dialog.items() == [("phrase", "Sapu nipis")]
    assert not win.unknown_dialog.malay_button.isVisibleTo(win.unknown_dialog)
    assert not win.print_button.isEnabled()


def test_new_pdf_forgets_malay_for_now(win, make_pdf):
    pdf = make_pdf(indication=["Sakit gigi"])
    win.open_pdf(pdf)
    win.set_choice(Language.CHINESE, Layout.STANDARD)
    win.unknown_dialog.malay_button.click()
    assert win.print_button.isEnabled()
    win.open_pdf(pdf)
    assert win.unknown_dialog is not None and win.unknown_dialog.items() == [("indication", "Sakit gigi")]
    assert not win.print_button.isEnabled()


def test_semai_is_shown_as_coming_soon_and_cannot_be_chosen(win, qtbot):
    from labelkita.gui.main_window import LANGS, choosable
    assert Language.SEMAI not in choosable(LANGS)
    tile = win.lang_box._group.button([l for l, *_ in LANGS].index(Language.SEMAI))
    assert not tile.isEnabled() and tile.sub_label.text() == "Coming soon"
    win.show(); qtbot.wait(30)
    qtbot.mouseClick(tile, Qt.MouseButton.LeftButton)
    assert win.lang_box.currentData() is Language.CHINESE


def test_lumoku_link_opens_the_plain_site_and_keeps_the_labels(win, qtbot, monkeypatch):
    from labelkita.gui import main_window as mw
    opened = []
    monkeypatch.setattr(mw.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    win.show()
    win.open_pdf(FIX / "sample-3-meds.pdf")
    win.set_choice(Language.CHINESE, Layout.LOW_VISION)
    assert win.lumoku_link.isVisible()
    qtbot.mouseClick(win.lumoku_link, Qt.MouseButton.LeftButton)
    assert opened == ["https://label.idqumc.com/"]  # the plain address: no patient data in it
    assert win.layout_box.currentData() is Layout.LOW_VISION and win.preview_count() == 6
    assert "No patient details" in win.message.text()


def test_tall_sidebar_has_no_empty_block_and_messages_do_not_move_it(win, qtbot):
    """Zar 2026-12-16: no wide empty space above Print. Spare room is shared out between the sections; only a
    message slot is kept above Print (a quiet note fills it), so a message coming and going moves nothing."""
    win.resize(1320, 860); win.show(); qtbot.wait(60)
    win.open_pdf(FIX / "sample-3-meds.pdf"); qtbot.wait(30)
    win.toast.hide(); qtbot.wait(30)
    assert win._compact == 0 and win._spread["gap"] > 0
    assert win.idle_note.isVisible() and not win.toast.isVisible()
    spare = win._side_scroll.viewport().height() - win._sidebar_need()
    assert spare <= win._toast_reserve() + 8  # nothing bigger than the message slot is left empty
    y = win.options_card.mapTo(win, win.options_card.rect().topLeft()).y()
    win._status("Ready to print. Check the preview, and untick any label you don't need.", "ok"); qtbot.wait(30)
    assert win.toast.isVisible() and not win.idle_note.isVisible()
    assert win.options_card.mapTo(win, win.options_card.rect().topLeft()).y() == y


def test_label_size_names_fit_and_fisicien_is_explained(win):
    assert [b.text() for b in win.size_box._group.buttons()] == ["9 × 6 cm", "8 × 6 cm"]
    assert "FiSiCien" in win.size_box.toolTip()
