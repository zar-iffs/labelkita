"""Finds cut-off text on screen. Used by the tests and the release check (scripts/check_ui_fit.py).

A widget "cuts" text when it is smaller than its own text needs, or when it sits partly outside the area
that shows it (its parent, or a scroll area's viewport that can't scroll that way). Each problem comes
back as one readable line, so a failing check says exactly what to fix.
"""
from __future__ import annotations

import html
import re

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QApplication, QComboBox, QGroupBox, QLabel,
                               QLineEdit, QScrollBar, QWidget)

# Windows draws a title bar of about 30 screen points above every window; the off-screen platform the
# check runs on reports none, so it is added before comparing a window with the screen. (v0.1.6: the
# Import USP dialog was 448 tall on a 464 screen, "fitted", and lost its buttons under the taskbar.)
TITLE_BAR = 32

# Qt sizes widgets from their normal state; a :hover/:checked/:default state that changes these is drawn
# bigger than the widget it sits in.
_SIZE_PROPS = ("font", "font-size", "font-weight", "font-family", "font-style", "padding", "padding-left",
               "padding-right", "padding-top", "padding-bottom", "margin", "letter-spacing", "min-width")


_STATES = ("hover", "pressed", "checked", "unchecked", "default", "focus", "disabled", "enabled", "selected",
           "on", "off", "open", "closed", "indeterminate", "active", "flat", "editable", "read-only")


def stylesheet_state_problems(qss: str) -> list[str]:
    """Rules for a state (e.g. QPushButton:default) that change the size of the text."""
    out = []
    for selectors, body in re.findall(r"([^{}]+)\{\{?([^{}]*)\}", qss):
        sel = selectors.strip()
        # states that change without Qt re-measuring the widget (":checked", ":default", ...); a double
        # colon is a sub-control ("::indicator"); ":horizontal"/":vertical" never change
        if not re.search(r"(?<!:):!?(?:" + "|".join(_STATES) + r")\b", sel):
            continue
        props = {p.split(":")[0].strip().lower() for p in body.split(";") if ":" in p}
        bad = sorted(props & set(_SIZE_PROPS))
        if bad:
            out.append(f"stylesheet state rule '{' '.join(sel.split())}' changes {', '.join(bad)}")
    return out


def _name(w: QWidget) -> str:
    text = ""
    if isinstance(w, (QLabel, QAbstractButton)):
        text = w.text()
    elif isinstance(w, QGroupBox):
        text = w.title()
    elif isinstance(w, QLineEdit):
        text = w.placeholderText()
    elif isinstance(w, QComboBox):
        text = w.currentText()
    text = re.sub(r"<[^>]+>", "", text).replace("\n", " ").strip()
    win = w.window().windowTitle() or type(w.window()).__name__
    oid = f"#{w.objectName()}" if w.objectName() else ""
    return f"[{win}] {type(w).__name__}{oid} '{text[:60]}'"


def _text_width(w: QWidget, text: str) -> int:
    fm = w.fontMetrics()
    lines = text.split("\n") if text else [""]
    # some scripts (Tamil) draw a little wider than their advance; take the larger of the two
    return max(max(fm.horizontalAdvance(t), fm.boundingRect(t).width()) for t in lines)


def _shows_text(w: QWidget) -> bool:
    if isinstance(w, QLabel):
        return bool(w.text().strip()) and (w.pixmap() is None or w.pixmap().isNull())
    if isinstance(w, QAbstractButton):
        return bool(w.text().strip())
    if isinstance(w, QGroupBox):
        return bool(w.title().strip())
    if isinstance(w, QLineEdit):
        return bool(w.placeholderText().strip()) and not w.text()
    if isinstance(w, QComboBox):
        return w.count() > 0
    return False


def _own_problems(w: QWidget) -> list[str]:
    """The widget is smaller than its own text."""
    width, height = w.width(), w.height()
    out = []
    if isinstance(w, QLabel):
        if w.wordWrap():
            need_h = w.heightForWidth(width)
            if need_h > height + 1:
                out.append(f"{_name(w)} needs {need_h}px height at width {width}, has {height}")
            # a single word longer than the line cannot wrap
            cr = w.contentsRect().width() - 2 * max(w.indent(), 0)
            plain = html.unescape(re.sub(r"<[^>]+>", " ", w.text()))
            # a zero-width space is a place where a long word (a web address) may break
            words = plain.replace("\u200b", " ").split()
            longest = max((_text_width(w, word) for word in words), default=0)
            if longest > cr + 1:
                out.append(f"{_name(w)} has a word {longest}px wide in a {cr}px line")
        else:
            hint = w.sizeHint()
            if w.textFormat() != Qt.TextFormat.RichText and "<" not in w.text():
                m = w.contentsMargins()
                need_w = max(hint.width(), _text_width(w, w.text()) + m.left() + m.right())
            else:
                need_w = hint.width()
            if need_w > width + 1:
                out.append(f"{_name(w)} needs {need_w}px width, has {width}")
            if hint.height() > height + 1:
                out.append(f"{_name(w)} needs {hint.height()}px height, has {height}")
    elif isinstance(w, QAbstractButton):
        hint = w.sizeHint()
        if hint.width() > width + 1:
            out.append(f"{_name(w)} needs {hint.width()}px width, has {width}")
        if hint.height() > height + 1:
            out.append(f"{_name(w)} needs {hint.height()}px height, has {height}")
    elif isinstance(w, QGroupBox):
        need = _text_width(w, w.title()) + 30
        if need > width:
            out.append(f"{_name(w)} title needs {need}px, has {width}")
    elif isinstance(w, QLineEdit):
        avail = w.width() - 22  # frame, QSS padding and the text margin
        need = _text_width(w, w.placeholderText())
        if need > avail:
            out.append(f"{_name(w)} placeholder needs {need}px, has {avail}")
    elif isinstance(w, QComboBox):
        avail = w.width() - 46  # frame, QSS padding and the drop-down arrow
        for i in range(w.count()):
            need = _text_width(w, w.itemText(i))
            if need > avail:
                out.append(f"{_name(w)} item '{w.itemText(i)[:50]}' needs {need}px, has {avail}")
    return out


def _clip_rect(w: QWidget, top: QWidget) -> QRect:
    """The part of w that its ancestors let be seen, in `top`'s coordinates. Inside a scroll area that can
    scroll a way, content outside the view counts as seen (the pharmacist can scroll to it)."""
    big = 10 ** 6
    visible = QRect(w.mapTo(top, w.rect().topLeft()), w.size())
    loose_h = loose_v = False
    p = w.parentWidget()
    while p is not None:
        sa = p.parentWidget()
        if isinstance(sa, QAbstractScrollArea) and p is sa.viewport():
            loose_h |= sa.horizontalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff \
                and sa.horizontalScrollBar().maximum() > 0
            loose_v |= sa.verticalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff \
                and sa.verticalScrollBar().maximum() > 0
        r = QRect(p.mapTo(top, p.rect().topLeft()), p.size())
        if loose_h:
            r.setLeft(-big); r.setRight(big)
        if loose_v:
            r.setTop(-big); r.setBottom(big)
        visible = visible.intersected(r)
        if p is top:
            break
        p = p.parentWidget()
    return visible


def problems(top: QWidget) -> list[str]:
    """Every cut-off text in a shown window or dialog."""
    out: list[str] = []
    screen = top.screen() or QApplication.primaryScreen()
    if screen is not None and top.isWindow():
        avail = screen.availableGeometry()
        frame = top.frameGeometry()
        w, h = frame.width(), frame.height()
        title = top.geometry().top() - frame.top()
        if title < TITLE_BAR:  # no real title bar reported (the off-screen test platform): add Windows' own
            h += TITLE_BAR - title
        if w > avail.width() or h > avail.height():
            out.append(f"[{top.windowTitle()}] window {w}x{h} (with its title bar) is bigger than the "
                       f"screen {avail.width()}x{avail.height()}, so its edge is cut off")
    for sa in [top] * isinstance(top, QAbstractScrollArea) + top.findChildren(QAbstractScrollArea):
        if not sa.isVisible() or sa.window() is not top:
            continue
        if sa.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff:
            bar = sa.horizontalScrollBar()
            if bar.value() != 0:
                out.append(f"[{top.windowTitle()}] {type(sa).__name__}#{sa.objectName()} is scrolled sideways "
                           f"by {bar.value()}px with no scroll bar, so its left edge is cut off")
    for w in top.findChildren(QWidget):
        if not w.isVisible() or w.window() is not top or isinstance(w, QScrollBar) or not _shows_text(w):
            continue  # (another window, such as a dialog, is checked on its own)
        if any(isinstance(a, QScrollBar) for a in _ancestors(w, top)):
            continue
        out += _own_problems(w)
        seen = _clip_rect(w, top)
        if seen.width() < w.width() - 1 or seen.height() < w.height() - 1:
            out.append(f"{_name(w)} is {w.width()}x{w.height()} but only {max(seen.width(), 0)}x"
                       f"{max(seen.height(), 0)} of it is visible (cut off by the window or a panel)")
    return out


def _ancestors(w: QWidget, top: QWidget):
    p = w.parentWidget()
    while p is not None and p is not top:
        yield p
        p = p.parentWidget()
