import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

FIX = Path(__file__).parent / "fixtures"

# A fake label laid out like a real MyPhIS drug label (rows, fonts and sizes copied from one; all details invented).
PAGE_W, PAGE_H = 257, 169

DEFAULT_LABEL = dict(
    facility="KLINIK KESIHATAN CONTOH (Tel: 000000000)",
    patient="ALI BIN CONTOH",
    ref="KKE00000000000001 Klinik Pesakit Luar",
    ic="00XXXXXX0001",
    drug=["Metformin 500mg Tab"],
    dose=["Ambil 1 biji 2 Kali Sehari"],
    route="-",
    how="Sila ambil ubat SELEPAS makan",
    notes=[],
    indication=["Kencing manis"],
    period="01/12/26-30/12/26 [30 hari]",
    quantity="60 biji",
    price="RM12.00",
    warning="UBAT TERKAWAL JAUHI DARIPADA KANAK-KANAK",
    printed="02/12/2026 09:30 AM",
)

SAMPLE_3_MEDS = [
    DEFAULT_LABEL,
    {**DEFAULT_LABEL, "drug": ["Simvastatin 20mg Tab"], "dose": ["Ambil 1 biji 1 Kali Sehari"],
     "how": "pada waktu malam", "indication": ["Kolesterol"], "quantity": "30 biji", "price": "RM6.00"},
    {**DEFAULT_LABEL, "drug": ["Omeprazole 20mg Cap"], "dose": ["Ambil 1 kapsul 1 Kali Sehari"],
     "how": "sebelum makan", "indication": ["Gastrik"], "quantity": "30 kapsul", "price": "RM9.00"},
]


def _row(c, top, font, size, text, x=4.0, right=None):
    y = PAGE_H - top - size * 0.77
    c.setFont(font, size)
    c.drawString(x, y, text)


def draw_label(c, f: dict, drop: str | None = None, extra: dict | None = None):
    """Draws one label. `drop` leaves a field out; `extra` adds rows: {after_field: [(font, size, text)]}."""
    B, R = "Helvetica-Bold", "Helvetica"
    extra = extra or {}

    def more(field, top):
        for font, size, text in extra.get(field, []):
            top += size + 1.5
            _row(c, top, font, size, text)

    if drop != "facility":
        c.setFont(B, 7); c.drawCentredString(PAGE_W / 2, PAGE_H - 9 - 7 * 0.77, f["facility"])
    more("facility", 9)
    if drop != "patient":
        _row(c, 21.8, B, 10, f["patient"])
    if drop != "ref":
        _row(c, 35.5, R, 7, f["ref"]); _row(c, 35.5, R, 7, f["ic"], x=197.6)
    top = 50.3
    if drop != "drug":
        for i, d in enumerate(f["drug"]):
            _row(c, top + 11.5 * i, B, 10, d)
    top = 65.3 + 11.5 * (len(f["drug"]) - 1)
    if drop != "dose":
        for i, d in enumerate(f["dose"]):
            _row(c, top + 9.5 * i, B, 8, d)
    if drop != "route":
        _row(c, 90.4, B, 9, f["route"])
    more("route", 90.4)
    if f["how"] and drop != "how":
        _row(c, 104.3, R, 8, f["how"])
    for i, n in enumerate(f["notes"]):
        _row(c, 115.3 + 9.3 * i, R, 8, n)
    if drop != "indication":
        for i, t in enumerate(f["indication"]):
            _row(c, 138.0 + 8 * i, B, 7, t, x=3)
    if drop != "period":
        _row(c, 148.5, R, 7, f["period"], x=3); _row(c, 148.5, R, 7, f["quantity"], x=138)
        if f["price"]:
            _row(c, 148.5, R, 7, f["price"], x=217.7)
    if drop != "warning":
        _row(c, 159.5, B, 6, f["warning"]); _row(c, 159.5, B, 6, f["printed"], x=191)
    more("warning", 159.5)


def write_labels_pdf(path: Path, labels: list[dict]) -> Path:
    c = canvas.Canvas(str(path), pagesize=(PAGE_W, PAGE_H))
    for f in labels:
        draw_label(c, f)
        c.showPage()
    c.save()
    return path


def write_label_pdf(path: Path, blank=False, drop: str | None = None, extra: dict | None = None,
                    **fields) -> Path:
    c = canvas.Canvas(str(path), pagesize=(PAGE_W, PAGE_H))
    if not blank:
        draw_label(c, {**DEFAULT_LABEL, **fields}, drop=drop, extra=extra)
    c.showPage(); c.save()
    return path


@pytest.fixture
def make_pdf(tmp_path):
    def _make(**kw):
        return write_label_pdf(tmp_path / "label.pdf", **kw)
    return _make


# The five labels of a real MyPhIS PDF (2026-12-03), with the patient, IC, reference number, clinic and
# dates replaced. Drug wording, layout, fonts and positions are as MyPhIS printed them.
_REAL = dict(DEFAULT_LABEL, period="01/12/26-03/12/26 [3 hari]", printed="02/12/2026 09:30 AM")
REAL_ANON_5_MEDS = [
    {**_REAL, "drug": ["Mixtard-30 100 IU/mL Penfill"], "dose": ["Suntik 1 unit 2 kali sehari"],
     "route": "Dibawah Kulit", "how": "",
     "notes": ["Suntik 30 minit SEBELUM makan. Simpan dalam petisejuk (2-8 C).", "Jangan Dibekukan."],
     "indication": ["Kencing manis"], "period": "01/12/26-19/01/27 [50 hari]",
     "quantity": "16 penfill cartridge", "price": "RM128.00"},
    {**_REAL, "drug": ["Prednisolone 5mg Tab"], "dose": ["Ambil 6 biji 1 Kali Sehari"], "route": "-",
     "how": "Sila ambil ubat SELEPAS makan",
     "notes": ["Ambil dos ubat mengikut arahan doktor/ ahli farmasi. Jangan berhenti",
               "ambil ubat dengan tiba-tiba."],
     "indication": ["-"], "quantity": "3000 biji", "price": "RM300.00"},
    {**_REAL, "drug": ["Benzyl B, Zinc & Balsam Peru Suppository"],
     "dose": ["Masukkan 1 supp 2 kali sehari, bila perlu"], "route": "ke dalam dubur",
     "how": "Dimasukkan dlm dubur",
     "notes": ["Basuh tangan sebelum dan selepas guna.. Jangan guna lebih dari 7", "hari."],
     "indication": ["Buasir"], "quantity": "14 supp", "price": "RM22.40"},
    {**_REAL, "drug": ["Chloramphenicol 5% w/v Ear Drops"], "dose": ["Titis 1 titis 3 kali sehari"],
     "route": "Dalam Telinga Kanan dan Kiri", "how": "Dititis dalam telinga",
     "notes": ["Lupuskan ubat 1 bulan selepas dibuka. Tarikh Luput:."],
     "indication": ["Antibiotik/Jangkitan"], "quantity": "25 bottle", "price": "RM294.75"},
    {**_REAL, "drug": ["Telmisartan 40mg Tab"], "dose": ["Ambil 1 biji 1 Kali Sehari"], "route": "-",
     "how": "Boleh diambil SEBELUM ATAU SELEPAS makan", "notes": [],
     "indication": ["Tekanan Darah Tinggi"], "quantity": "300 biji", "price": "RM99.00"},
]
