"""Help: how LabelKita 2.0 works, and common questions."""
from __future__ import annotations

from .. import APP_NAME
from .dialog_base import ScrollDialog
from .widgets import label

LUMOKU_URL = "https://label.idqumc.com"

HELP = [
    ("How it works", f"Save the patient's label PDF from MyPhIS, then drop it on {APP_NAME} (one PDF at a time). "
                     "Each medicine gets two large-print labels: label 1 says what the medicine is and what it is "
                     "for, with a USP picture when USP has one (high blood pressure, lungs, heart, headache, "
                     "stomach); label 2 says how to take it, with USP pictures. Untick any label you don't need, then "
                     "click Print."),
    ("Who it is for", "Patients who find reading hard, and patients who don't read Malay well. The pictures carry "
                      "the instruction; the Malay words stay exactly as MyPhIS printed them, so you and the "
                      "patient's family can check them."),
    ("Why does an instruction have no picture?", "USP has no picture for some MyPhIS instructions, such as plain "
                      "\"after meals\" or \"do not stop suddenly\". The label then keeps the words only, and the "
                      "screen marks it in yellow so you can explain it at the counter. The app never prints a "
                      "picture that says something different from the doctor's instruction."),
    ("Once a day", "A medicine taken once a day shows USP's \"Take in the morning\" picture, unless MyPhIS says "
                   "evening, night or bedtime."),
    ("USP pictograms", "USP licenses its pictograms to each user. Each computer imports its own copy once "
                       "(Settings > USP pictograms). The pictures are used unchanged and never leave the computer."),
    ("Patient privacy", f"{APP_NAME} works offline. Patient details stay on this computer and are cleared when "
                        "you close the PDF or the app. Nothing is saved after printing."),
    ("Label printers", "Labels are 9 × 6 cm, the usual MyPhIS label. The first time you print, pick your "
                       "label printer; it is remembered."),
    ("Blind patients", f"Keep using the LUMOKU QR label for now: {LUMOKU_URL}"),
]


class HelpDialog(ScrollDialog):
    def __init__(self, parent=None):
        super().__init__("Help", f"Help · {APP_NAME}", 600, 620, parent)
        for i, (q, a) in enumerate(HELP):
            if i:
                self.body.addSpacing(14)
            self.body.addWidget(label(q, "K2RowName"))
            self.body.addSpacing(3)
            self.body.addWidget(label(a, "K2StepText"))
        self.body.addStretch(1)
