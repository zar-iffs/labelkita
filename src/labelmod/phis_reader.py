"""Read PhIS label PDFs (one label per page) into PhisLabel objects.

Fields are found by their printed labels ("Nama:", "Kuantiti:" ...), not by
coordinates, so small layout shifts don't break reading. If any field is
missing the whole read fails with the page and field named: a partial label
must never be printed.
"""
from __future__ import annotations

import re
from pathlib import Path

import pdfplumber

from .model import PhisLabel, ReadError

_LINE_TOLERANCE = 2.0  # points; words whose tops differ less than this share a line


def read_phis_pdf(path: Path) -> list[PhisLabel]:
    try:
        pdf = pdfplumber.open(str(path))
    except Exception as exc:  # pdfplumber raises several types for junk input
        raise ReadError(f"{Path(path).name} is not a readable PDF") from exc
    with pdf:
        return [_read_page(i, page) for i, page in enumerate(pdf.pages, start=1)]


def _lines(page) -> list[tuple[list[dict], str]]:
    words = sorted(page.extract_words(extra_attrs=["fontname"], keep_blank_chars=False),
                   key=lambda w: (round(w["top"]), w["x0"]))
    lines: list[list[dict]] = []
    for w in words:
        if lines and abs(lines[-1][0]["top"] - w["top"]) < _LINE_TOLERANCE:
            lines[-1].append(w)
        else:
            lines.append([w])
    out = []
    for ws in lines:
        ws.sort(key=lambda w: w["x0"])
        out.append((ws, " ".join(w["text"] for w in ws)))
    return out


def _field(page_no: int, texts: list[str], label: str, *, stop: str | None = None) -> str:
    for t in texts:
        m = re.search(re.escape(label) + r"\s*(.*)", t)
        if m:
            value = m.group(1)
            if stop and stop in value:
                value = value.split(stop)[0]
            value = value.strip()
            if value:
                return value
    raise ReadError(f"page {page_no}: could not find '{label.strip()}' on the label")


def _read_page(page_no: int, page) -> PhisLabel:
    lines = _lines(page)
    if not lines:
        raise ReadError(f"page {page_no}: no readable text (is this a scanned image?)")
    texts = [t for _, t in lines]
    if len(texts) < 3:
        raise ReadError(f"page {page_no}: too little text to be a PhIS label")

    def idx(pred, what: str) -> int:
        for i, t in enumerate(texts):
            if pred(t):
                return i
        raise ReadError(f"page {page_no}: could not find '{what}' on the label")

    patient = _field(page_no, texts, "Nama:")
    ic = _field(page_no, texts, "No. KP:", stop="RN:")
    rn = _field(page_no, texts, "RN:")
    quantity = _field(page_no, texts, "Kuantiti:", stop="Tarikh:")
    date = _field(page_no, texts, "Tarikh:")
    prepared_by = _field(page_no, texts, "Disediakan oleh:")

    i_ic = idx(lambda t: "No. KP:" in t or "RN:" in t, "No. KP")
    i_untuk = idx(lambda t: t.startswith("Untuk "), "Untuk")
    indication = texts[i_untuk][len("Untuk "):].strip()

    i_ambil = next((i for i in range(i_ic + 1, i_untuk) if texts[i].startswith("Ambil")), None)
    if i_ambil is None:
        raise ReadError(f"page {page_no}: could not find the instruction (a line starting 'Ambil')")

    drug_lines = texts[i_ic + 1:i_ambil]
    if not drug_lines:
        raise ReadError(f"page {page_no}: could not find the drug name")
    instruction_lines = texts[i_ambil:i_untuk]

    return PhisLabel(
        page=page_no,
        facility_name=texts[0],
        facility_address=texts[1],
        patient_name=patient,
        ic_number=ic,
        rn=rn,
        drug=" ".join(drug_lines),
        instruction_lines=instruction_lines,
        indication=indication,
        quantity=quantity,
        date=date,
        prepared_by=prepared_by,
        warning=texts[-1],
    )
