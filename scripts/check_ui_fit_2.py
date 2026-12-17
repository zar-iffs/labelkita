"""Opens every LabelKita 2.0 window and dialog off screen and fails if any text is cut off.

Same idea and arguments as scripts/check_ui_fit.py (which checks the 0.1.x app):

    python scripts/check_ui_fit_2.py --screen 1366x768 --scale 1.5 [--shots DIR] [--usp-zip ZIP]

Without --usp-zip it uses plain grey stand-in pictures (USP's own files are never in the repository).
Exit code 0 = nothing cut off. Otherwise every problem is printed, one per line.
"""
from __future__ import annotations

import argparse
import io
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_ui_fit import FIXTURE, _platform  # noqa: E402


def _stand_ins() -> None:
    from PIL import Image
    from labelkita import usp
    buf = io.BytesIO(); Image.new("L", (170, 210), 128).save(buf, "GIF")
    d = usp.usp_dir(); d.mkdir(parents=True, exist_ok=True)
    for n in (set(usp.USP_MAP.values()) | set(usp.USP_ONLY.values()) | set(usp.SCHEDULE.values())
              | set(usp.SCHEDULE_WITH_MEALS.values())):
        (d / f"{n}.GIF").write_bytes(buf.getvalue())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--screen", default="1366x768")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--shots", type=Path)
    ap.add_argument("--usp-zip", type=Path, help="a USP GIF zip, for screenshots that look real (local use only)")
    a = ap.parse_args(argv)
    os.environ["QT_QPA_PLATFORM"], cfg_dir = _platform(a.screen, a.scale)
    os.environ["LABELKITA_HOME"] = tempfile.mkdtemp(prefix="labelkita2-home-")
    os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")
    sys.path.insert(0, str(ROOT / "src"))

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QWidget
    here = os.getcwd()
    os.chdir(cfg_dir)
    try:
        app = QApplication([])
    finally:
        os.chdir(here)
    screen = app.primaryScreen()
    tag = f"{a.screen}@{round(a.scale * 100)}%"
    if abs(screen.devicePixelRatio() - a.scale) > 0.01:
        print(f"{tag}: the simulated screen did not load", file=sys.stderr)
        return 2

    from labelkita import usp
    from labelkita.gui import fitcheck, theme
    from labelkita.layout import LabelSize
    from labelkita2.app import build_window
    from labelkita2.gui import style
    from labelkita2.gui.help_dialog import HelpDialog

    found: list[str] = []
    seen: set[str] = set()
    shot_n = [0]
    skin = ""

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
        d.show(); check(d, what); d.close(); d.deleteLater()

    for skin in theme.SKINS:
        for p in fitcheck.stylesheet_state_problems(style.stylesheet(skin)):
            found.append(f"{skin}: {p}")
        usp.remove()
        style.apply(app, skin)
        win = build_window()
        win.settings.skin = skin
        win.show_fitted()
        if win.isMaximized():  # a maximised window on Windows still loses its title bar's height
            avail = screen.availableGeometry()
            win.setWindowState(Qt.WindowState.WindowNoState); app.processEvents()
            win.setGeometry(avail.x(), avail.y() + fitcheck.TITLE_BAR, avail.width(),
                            avail.height() - fitcheck.TITLE_BAR)
        check(win, "first run, add USP pictograms")
        win.show_message("No USP pictogram GIFs (such as 18.GIF) were found in this zip. Use the GIF zip from "
                         "USP's email, not the EPS one.", "error")
        check(win, "first run, import error")
        if a.usp_zip:
            usp.import_zip(a.usp_zip)
        else:
            _stand_ins()
        win.show_message("")
        win._show_page()
        check(win, "empty, drop the PDF")
        win.open_pdf(FIXTURE)
        for size in LabelSize:
            win.settings.label_size = size
            win.apply_settings()
            check(win, f"labels, {size.name}")
        win.settings.label_size = LabelSize.STANDARD_90x60
        win.apply_settings()
        win._toggle_all()
        check(win, "labels, none ticked")
        win._toggle_all()
        for kind, text in [("ok", "Sent 10 labels to the printer."),
                           ("error", "Can't use this PDF: line 7 on label 2 isn't recognised, so the whole PDF was "
                                     "refused. Use the MyPhIS label for this patient.")]:
            win.show_message(text, kind)
            check(win, f"labels, {kind} message")
        if not win.isMaximized():
            win.resize(win.minimumSize())
            check(win, "labels at the smallest window size")
            win.close_document()
            check(win, "empty at the smallest window size")
            win.open_pdf(FIXTURE)
        dialog(win.settings_dialog(), "Settings")
        dialog(HelpDialog(win), "Help")
        ab = win.about_dialog()
        ab.show(); check(ab, "About")
        for result in [("ok", "The phrase list is up to date.\nYou have the latest version (2.0.0).", False, True),
                       ("ok", "The phrase list is up to date.\nLabelKita 2.0.1 is available. Download it, unzip it "
                              "and use it in place of this one.", True, True),
                       ("error", "Update check failed. GitHub did not answer (rate limit). Try again in an hour. "
                                 "Nothing was changed.", False, False)]:
            ab._on_updated = None
            ab._show_result(result)
            check(ab, f"About, update {result[0]}")
        ab.close(); ab.deleteLater()
        win.close_document()
        win.close(); win.deleteLater()
        app.processEvents()

    for line in found:
        print(line)
    print(f"{tag}: {len(found)} problem(s)", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
