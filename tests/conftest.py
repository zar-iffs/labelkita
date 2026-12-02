import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path

import pytest
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

FIX = Path(__file__).parent / "fixtures"

BASE_LINES = [
    ("Helvetica-Bold", 7.5, "FARMASI KLINIK KESIHATAN CONTOH", True),
    ("Helvetica", 5, "Jalan Ujian 1, 00000 Bandar Sampel. Tel: 00-0000 0000", True),
    ("Helvetica", 6, "Nama: ALI BIN CONTOH", False),
    ("Helvetica", 6, "No. KP: 000101-00-0001|RN: RN0000001", False),
    ("DRUG", 8.5, None, False),
    ("Helvetica-Bold", 8, "Ambil 1 biji 2 kali sehari", False),
    ("Helvetica-Bold", 8, "selepas makan", False),
    ("Helvetica", 7, "Untuk kencing manis", False),
    ("Helvetica", 6, "Kuantiti: 60 biji|Tarikh: 02/12/2026", False),
    ("Helvetica", 6, "Disediakan oleh: FARMASI CONTOH", False),
]


def write_label_pdf(path: Path, drug_lines=("METFORMIN HCL 500MG TABLET",), drop: str | None = None,
                    instruction=None, blank=False, after_untuk=(), indication=("Untuk kencing manis",),
                    footer=None, address=("Jalan Ujian 1, 00000 Bandar Sampel. Tel: 00-0000 0000",)) -> Path:
    w, h = 90 * mm, 60 * mm
    c = canvas.Canvas(str(path), pagesize=(w, h))
    if not blank:
        y = h - 12
        for font, size, text, centred in BASE_LINES:
            if font == "DRUG":
                y -= 4
                for d in drug_lines:
                    c.setFont("Helvetica-Bold", size); c.drawString(9, y, d); y -= size + 3
                continue
            if instruction is not None and text.startswith(("Ambil", "selepas")):
                if text.startswith("Ambil"):
                    for t in instruction:
                        c.setFont(font, size); c.drawString(9, y, t); y -= size + 3
                continue
            if drop and drop in text:
                text = "|".join(p for p in text.split("|") if drop not in p)
                if not text:
                    continue
            if text and text.startswith("Untuk"):
                for t in indication:
                    c.setFont(font, size); c.drawString(9, y, t); y -= size + 3
                for t in after_untuk:
                    c.setFont(font, size); c.drawString(9, y, t); y -= size + 3
                continue
            if text and text.startswith("Jalan"):
                for t in address:
                    c.setFont(font, size); c.drawCentredString(w / 2, y, t); y -= size + 3
                continue
            if drop and drop in text:
                text = "|".join(p for p in text.split("|") if drop not in p)
                if not text:
                    continue
            c.setFont(font, size)
            parts = text.split("|")
            if centred:
                c.drawCentredString(w / 2, y, parts[0])
            else:
                c.drawString(9, y, parts[0])
                if len(parts) > 1:
                    c.drawRightString(w - 9, y, parts[1])
            y -= size + 3
        c.setFont("Helvetica-Bold", 5.5)
        c.drawCentredString(w / 2, 14 if footer else 8, "JAUHKAN DARIPADA KANAK-KANAK")
        if footer:
            c.setFont("Helvetica", 5); c.drawCentredString(w / 2, 6, footer)
    c.showPage(); c.save()
    return path


@pytest.fixture
def make_pdf(tmp_path):
    def _make(**kw):
        return write_label_pdf(tmp_path / "label.pdf", **kw)
    return _make
