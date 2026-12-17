"""Opens every LabelKita window and dialog off screen and fails if any text is cut off.

Runs each window in both skins (counting the Windows title bar), with every language that can be chosen (their words appear in the app),
on a simulated screen and Windows display scaling. One run = one screen and one scaling, because Qt
fixes those when the app starts; tests/test_ui_fit.py and the release workflow run the whole matrix:

    python scripts/check_ui_fit.py --screen 1366x768 --scale 1.5 [--shots DIR]

Exit code 0 = nothing cut off. Otherwise every problem is printed, one per line.
--shots saves a picture of every window it checked, to look at by eye.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "phis-real-anon-5-meds.pdf"
TASKBAR = 48  # Windows taskbar height, in screen points


def _platform(screen: str, scale: float) -> tuple[str, Path]:
    """Simulate a Windows screen: its size in pixels, shown at `scale` (1.25 = 125%). Returns the platform
    setting and the folder it must be read from: the file is named without its folder, because a Windows
    path's "C:" would end Qt's platform setting at the colon."""
    w, h = (int(x) for x in screen.lower().split("x"))
    cfg = {"synchronousWindowSystemEvents": True, "windowFrameMargins": False,
           "screens": [{"name": "screen", "x": 0, "y": 0, "width": round(w / scale),
                        "height": round(h / scale) - TASKBAR, "logicalDpi": 96, "logicalBaseDpi": 96,
                        "dpr": scale}]}
    path = Path(tempfile.mkdtemp(prefix="labelkita-fit-")) / "screen.json"
    path.write_text(json.dumps(cfg))
    return f"offscreen:configfile={path.name}", path.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--screen", default="1366x768")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--shots", type=Path)
    a = ap.parse_args(argv)
    os.environ["QT_QPA_PLATFORM"], cfg_dir = _platform(a.screen, a.scale)
    os.environ["LABELKITA_HOME"] = tempfile.mkdtemp(prefix="labelkita-home-")
    os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")  # as on Windows
    sys.path.insert(0, str(ROOT / "src"))

    from PySide6.QtWidgets import QApplication, QWidget
    here = os.getcwd()
    os.chdir(cfg_dir)  # Qt reads the screen file when the app starts
    try:
        app = QApplication([])
    finally:
        os.chdir(here)
    screen = app.primaryScreen()
    print(f"screen {screen.availableGeometry().width()}x{screen.availableGeometry().height()} "
          f"at {screen.devicePixelRatio():g}x", file=sys.stderr)
    from labelkita.app import build_window
    from labelkita.gui import fitcheck, theme
    from labelkita.gui.about_dialog import AboutDialog
    from labelkita.gui.contribute_dialog import ContributeDialog
    from labelkita.gui.help_dialog import HelpDialog
    from labelkita.gui.main_window import LANGS, LAYOUTS, SIZES, choosable
    from labelkita.gui.unknown_phrases_dialog import UnknownPhrasesDialog
    from labelkita.layout import LabelSize
    from labelkita.model import Language, Layout

    tag = f"{a.screen}@{round(a.scale * 100)}%"
    if abs(screen.devicePixelRatio() - a.scale) > 0.01:
        print(f"{tag}: the simulated screen did not load", file=sys.stderr)
        return 2
    found: list[str] = []
    seen: set[str] = set()
    shot_n = [0]

    def check(w: QWidget, what: str) -> None:
        app.processEvents(); app.processEvents()
        for p in fitcheck.problems(w):
            line = f"{tag} {skin}: {what}: {p}"
            if line not in seen:
                seen.add(line); found.append(line)
        if a.shots:
            a.shots.mkdir(parents=True, exist_ok=True)
            shot_n[0] += 1
            safe = "".join(c if c.isalnum() else "-" for c in what)[:60]
            w.grab().save(str(a.shots / f"{skin}-{shot_n[0]:03d}-{safe}.png"))

    def dialog(d: QWidget, what: str) -> None:
        d.show()
        check(d, what)
        d.close(); d.deleteLater()

    for skin in theme.SKINS:
        for p in fitcheck.stylesheet_state_problems(theme.stylesheet(skin)):
            found.append(f"{skin}: {p}")
        theme.apply(app, skin)
        win = build_window()
        win.set_skin(skin)
        win.show_fitted()
        if win.isMaximized():  # a maximised window on Windows still loses its title bar's height
            avail = screen.availableGeometry()
            from PySide6.QtCore import Qt
            win.setWindowState(Qt.WindowState.WindowNoState); app.processEvents()
            win.setGeometry(avail.x(), avail.y() + fitcheck.TITLE_BAR, avail.width(),
                            avail.height() - fitcheck.TITLE_BAR)
        check(win, "main window, empty")
        sb = win._side_scroll.verticalScrollBar()
        print(f"{tag} {skin}: sidebar " + (f"scrolls by {sb.maximum()} px" if sb.maximum() else "fits without scrolling")
              + f" (compact level {win._compact})", file=sys.stderr)
        win.open_pdf(FIXTURE)
        for lang in choosable(LANGS):
            for lay in choosable(LAYOUTS):
                win.set_choice(lang, lay)
                if win.unknown_dialog is not None and win.unknown_dialog.isVisible():
                    check(win.unknown_dialog, f"new wording dialog ({lang.name}, {lay.name})")
                    win.unknown_dialog.reject()
                check(win, f"main window, {lang.name} {lay.name}")
        from labelkita.gui.main_window import ZOOM_STEPS
        win.set_choice(Language.CHINESE, Layout.STANDARD)
        for z in (ZOOM_STEPS[0], 100, ZOOM_STEPS[-1], None):
            win.set_zoom(z)
            check(win, f"main window, zoom {z or 'fit'}")
        for size, *_ in SIZES:
            win.set_label_size(size)
            check(win, f"main window, {size.name}")
        win.set_label_size(LabelSize.STANDARD_90x60)
        win.set_choice(Language.CHINESE, Layout.STANDARD)
        messages = [("ok", "Ready to print. Check the preview, and untick any label you don't need."),
                           ("warn", "3 item(s) need a translation before printing."),
                           ("error", "Can't use this PDF: line 7 on label 2 isn't recognised, so the whole "
                                     "PDF was refused. Use the MyPhIS label for this patient.")]
        for kind, text in messages:
            win._status(text, kind)
            check(win, f"main window, {kind} message")
            # the message sits above Print in the sidebar: it must not push the steps into scrolling
            app.processEvents()
            print(f"{tag} {skin}: with {kind} message, sidebar "
                  + (f"scrolls by {sb.maximum()} px" if sb.maximum() else "fits without scrolling")
                  + f" (compact level {win._compact}), message "
                  + ("above Print" if win._side.isAncestorOf(win.toast) else "under Check and print"), file=sys.stderr)
        win.usp_button.setText("Re-import USP set")
        check(win, "main window, USP set imported")
        # the smallest the window may be made
        if not win.isMaximized():
            win.resize(win.minimumSize())
            # every layout and message again: at the smallest size the wrapped lines have the least room
            for lang, *_ in LANGS:
                for lay, *_ in LAYOUTS:
                    win.set_choice(lang, lay)
                    if win.unknown_dialog is not None and win.unknown_dialog.isVisible():
                        win.unknown_dialog.reject()
                    check(win, f"main window at its minimum size, {lang.name} {lay.name}")
            for lang, *_ in LANGS:  # a message and the 'not yet verified' banner together
                win.set_choice(lang, Layout.STANDARD)
                if win.unknown_dialog is not None and win.unknown_dialog.isVisible():
                    win.unknown_dialog.reject()
                for kind, text in messages:
                    win._status(text, kind)
                    check(win, f"main window at its minimum size, {lang.name}, {kind} message")

        dialog(win.usp_notice_box(), "Import USP pictograms")
        from labelkita.gui.main_window import USP_NOTICE
        from labelkita.gui.usp_notice_dialog import UspNoticeDialog
        url = "https://www.usp.org/health-quality-safety/usp-pictograms"
        dialog(UspNoticeDialog((USP_NOTICE.format(url=url) + "\n\n") * 3, url, win), "Import USP pictograms, long text")
        dialog(HelpDialog(win), "Help")
        c = ContributeDialog(win.table, win)
        for i in range(c.kind_box.count()):
            c.kind_box.setCurrentIndex(i)
            c.show(); check(c, f"Contribute, type {i}")
        # after Suggest translation: the warning line and the 'I have checked' tick box are showing
        c.key_edit.setText("Kumur mulut selepas guna inhaler")
        c._suggested = {"zh": "使用吸入器后漱口", "ta": "இன்ஹேலர் பயன்படுத்திய பின் வாய் கொப்பளிக்கவும்"}
        c.zh_edit.setText(c._suggested["zh"]); c.ta_edit.setText(c._suggested["ta"])
        c.suggest_note.show(); c.checked_box.show()
        c._say("Suggested Chinese and Tamil. Check and correct it, tick the box, then Save word.", "ok")
        check(c, "Contribute, after Suggest translation")
        c.close(); c.deleteLater()
        ab = AboutDialog(win.table, on_data_updated=lambda: None, parent=win)
        ab.show(); check(ab, "About")
        for result in [("ok", "You have the latest version (0.1.4).", None, False),
                       ("ok", "Version 0.2.0 is available. New phrases and pictograms.\nThe phrase list and "
                              "pictograms have been updated.\nDownload the new app version, unzip it and use "
                              "it in place of this one.", "https://example.invalid/app.zip", False),
                       ("error", "Update check failed. GitHub did not answer (rate limit). Try again in an "
                                 "hour. Nothing was changed.", None, False)]:
            ab._show_result(result)
            check(ab, f"About, update {result[0]}")
        ab.start_check = None
        ab.update_button.setText("Checking…")
        check(ab, "About, checking")
        ab.close(); ab.deleteLater()
        for lang in (Language.CHINESE, Language.TAMIL, Language.SEMAI):
            d = UnknownPhrasesDialog([("indication", "Antibiotik/Jangkitan", lang),
                                      ("phrase", "Boleh diambil SEBELUM ATAU SELEPAS makan", lang),
                                      ("template", "{dose} {unit} {tpd} kali sehari", lang)], win.table, win)
            d.problem.setText("The sentence pattern must keep {dose}, {unit} and {tpd}.")
            dialog(d, f"new wording dialog, {lang.name}")
        win.close_document()
        win.close(); win.deleteLater()
        app.processEvents()

    for line in found:
        print(line)
    print(f"{tag}: {len(found)} problem(s)", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
