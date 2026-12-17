"""How this works + FAQ."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .screenfit import resize_within_screen

HOW = [
    ("Save the label from MyPhIS", "Print or save the patient's medicine labels as a PDF from MyPhIS, as you do today."),
    ("Drop it in", "Drag the PDF onto the window (one file at a time) or click the drop area to browse."),
    ("Choose language and layout", "Chinese or Tamil (Semai is coming soon). Standard keeps the usual label; Low vision prints two "
     "large-print labels per medicine (what it is, then how to take it). Deaf patients who read get the "
     "Standard label, with its big dose line and pictures."),
    ("Check the preview", "Every label is shown at about real size. The small Malay line lets you check the "
     "translation against the original."),
    ("Print", "Print straight to the label printer. The new label replaces the MyPhIS label."),
]

FAQ = [
    ("Does any patient information leave this computer?",
     "No. The app works offline. The PDF is read in memory and nothing about the patient is saved after you "
     "close it. 'Check for updates' only downloads the phrase list and pictograms."),
    ("What if the app doesn't know a word on the label?",
     "It stops and asks before printing. Only fill it in if you speak that language. It never guesses."),
    ("What does 'not yet verified' mean?",
     "A translation added at the counter or drafted, but not yet checked by an appointed verifier. It prints, "
     "and the yellow note reminds you to check it with the patient."),
    ("Why was my PDF refused?",
     "If any line on the label isn't recognised, the whole PDF is refused so nothing is dropped from the "
     "label. Use the MyPhIS label for that patient and tell the phrase list keeper."),
    ("Why one PDF at a time?",
     "To avoid mixing up patients. Drop or open one patient's PDF, print, then the next."),
    ("A label says the text is too long. What now?",
     "Try the 9 × 6 cm label or the Standard layout. The app shrinks text to a safe minimum and never cuts it off."),
    ("How do I add words or pictograms?",
     "Use Contribute (the pen icon). Add the Malay wording exactly as MyPhIS prints it, with its translation, "
     "then export your contributions and send the file to the phrase list keeper."),
    ("What does Suggest translation do?",
     "In Contribute, it fills empty Chinese and Tamil boxes with a machine translation of the Malay wording, "
     "to save typing. It runs offline on this computer (a one-time optional download of about 600 MB) and "
     "never sends anything. Suggestions are often wrong, especially disease names: check and correct them, "
     "tick 'I have checked', then Save word. Nothing prints from a suggestion you haven't saved."),
    ("What about fully blind patients?",
     "Click 'Blind or Deaf (BIM)? LUMOKU' beside 'Choose a layout'. It opens KKM's LUMOKU website in "
     "your browser, where you make their QR label as usual. Only the website's address is opened; no "
     "patient details are sent."),
    ("Can deaf patients get a sign-language video?",
     "Yes, from the same LUMOKU link: LUMOKU's QR links to a Malaysian Sign Language video. You can print "
     "LabelKita's Standard label as well, for the big dose line and pictures."),
    ("When is Semai coming?",
     "When its phrase list has been written and checked. Until then it is shown but can't be chosen.")
]


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How this works & FAQ")
        resize_within_screen(self, 620, 680)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 16, 20, 18)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setObjectName("DialogScroll")
        host = QWidget(); host.setObjectName("DialogHost")
        v = QVBoxLayout(host); v.setContentsMargins(8, 8, 8, 8); v.setSpacing(10)
        self._texts: list[str] = []

        def add(text, name, wrap=True):
            l = QLabel(text); l.setObjectName(name); l.setWordWrap(wrap)
            v.addWidget(l)
            self._texts.append(text)

        from .logo import logo_pixmap
        lg = QLabel(); lg.setPixmap(logo_pixmap(56)); lg.setFixedSize(56, 56)
        v.addWidget(lg)
        add("How this works", "DialogHeading")
        for i, (t, body) in enumerate(HOW, 1):
            card = QLabel(f"<b>{i}. {t}</b><br>{body}")
            card.setObjectName("HelpCard"); card.setWordWrap(True)
            v.addWidget(card)
            self._texts += [t, body]
        v.addSpacing(8)
        add("FAQ", "DialogHeading")
        for q, a in FAQ:
            card = QLabel(f"<b>{q}</b><br>{a}")
            card.setObjectName("HelpCard"); card.setWordWrap(True)
            v.addWidget(card)
            self._texts += [q, a]
        v.addStretch()
        scroll.setWidget(host)
        outer.addWidget(scroll)
        close = QPushButton("Close"); close.setDefault(True); close.clicked.connect(self.accept)
        outer.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)

    def all_text(self) -> str:
        return "\n".join(self._texts)
