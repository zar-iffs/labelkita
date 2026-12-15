"""Read MyPhIS drug label PDFs (one label per page) into PhisLabel objects.

The MyPhIS label prints no field names, so each line is recognised by its font
(size and weight) and its order on the label:

    bold 7     clinic name and phone
    bold 10    patient name, then the drug name (may wrap)
    regular 7  reference number + clinic | IC, later: period | quantity | price
    bold 8     dose line ("Ambil 1 biji 2 kali sehari")
    bold 9     route ("Dibawah Kulit", or "-")
    regular 8  how to use (just under the route), then notes (may wrap)
    bold 7     indication (or "-")
    bold 6     warning | print date and time

Every line must be placed. Any line the reader does not recognise stops the
read with the page and the line named, so nothing on the MyPhIS label is ever
silently dropped and a partial label is never printed.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from .model import PhisLabel, ReadError

_LINE_TOLERANCE = 2.0   # points; words whose tops differ less than this share a line
_COLUMN_GAP = 12.0      # points; a wider gap between words starts a new column
_HOW_TO_USE_BAND = 19.0  # points below the route line where the how-to-use line sits; notes start lower

NONE_MARK = "-"


@dataclass
class _Row:
    top: float
    size: int
    bold: bool
    columns: list[str]

    @property
    def text(self) -> str:
        return " | ".join(self.columns)

    @property
    def kind(self) -> tuple[int, bool]:
        return self.size, self.bold


def read_phis_pdf(path: Path) -> list[PhisLabel]:
    try:
        pdf = pdfplumber.open(str(path))
    except Exception as exc:  # pdfplumber raises several types for junk input
        raise ReadError(f"{Path(path).name} is not a readable PDF") from exc
    with pdf:
        return [_read_page(i, page) for i, page in enumerate(pdf.pages, start=1)]


def _rows(page) -> list[_Row]:
    words = sorted(page.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=False),
                   key=lambda w: (round(w["top"]), w["x0"]))
    groups: list[list[dict]] = []
    for w in words:
        if groups and abs(groups[-1][0]["top"] - w["top"]) < _LINE_TOLERANCE:
            groups[-1].append(w)
        else:
            groups.append([w])
    rows = []
    for ws in groups:
        ws.sort(key=lambda w: w["x0"])
        cols: list[list[dict]] = [[ws[0]]]
        for a, b in zip(ws, ws[1:]):
            if b["x0"] - a["x1"] > _COLUMN_GAP:
                cols.append([b])
            else:
                cols[-1].append(b)
        rows.append(_Row(top=ws[0]["top"], size=round(ws[0]["size"]), bold="Bold" in ws[0]["fontname"],
                         columns=[" ".join(w["text"] for w in c) for c in cols]))
    return rows


_FACILITY = (7, True)
_NAME_OR_DRUG = (10, True)
_SMALL = (7, False)
_DOSE = (8, True)
_ROUTE = (9, True)
_TEXT = (8, False)
_INDICATION = (7, True)
_WARNING = (6, True)


def _blank_if_none(s: str) -> str:
    return "" if s.strip() == NONE_MARK else s.strip()


def _read_page(page_no: int, page) -> PhisLabel:
    rows = _rows(page)
    if not rows:
        raise ReadError(f"page {page_no}: no readable text (is this a scanned image?)")
    if len(rows) < 5:
        raise ReadError(f"page {page_no}: too little text to be a MyPhIS label")
    i = 0

    def unexpected(r: _Row) -> ReadError:
        return ReadError(f"page {page_no}: unexpected line '{r.text}'. The label layout isn't recognised, "
                         "so it won't be converted.")

    def take(kind, what: str, *, cols: int | None = None) -> _Row:
        nonlocal i
        if i >= len(rows):
            raise ReadError(f"page {page_no}: could not find the {what} on the label")
        r = rows[i]
        if r.kind != kind:
            raise ReadError(f"page {page_no}: could not find the {what} on the label "
                            f"(found '{r.text}' instead)")
        if cols is not None and len(r.columns) != cols:
            raise unexpected(r)
        i += 1
        return r

    def take_more(kind, *, cols: int = 1) -> list[_Row]:
        nonlocal i
        out = []
        while i < len(rows) and rows[i].kind == kind:
            if len(rows[i].columns) != cols:
                raise unexpected(rows[i])
            out.append(rows[i]); i += 1
        return out

    facility = take(_FACILITY, "clinic name", cols=1).columns[0]
    patient = take(_NAME_OR_DRUG, "patient name", cols=1).columns[0]

    ids = take(_SMALL, "reference number and IC", cols=2)
    ref_and_clinic = ids.columns[0].split(" ", 1)
    ref_no, clinic = ref_and_clinic[0], (ref_and_clinic[1] if len(ref_and_clinic) > 1 else "")
    ic = ids.columns[1]

    drug_rows = take_more(_NAME_OR_DRUG)
    if not drug_rows:
        raise ReadError(f"page {page_no}: could not find the drug name on the label")
    drug = " ".join(r.columns[0] for r in drug_rows)

    dose_rows = take_more(_DOSE)
    if not dose_rows:
        raise ReadError(f"page {page_no}: could not find the dose line (e.g. 'Ambil 1 biji ...') on the label")
    dose_line = " ".join(r.columns[0] for r in dose_rows)

    route_row = take(_ROUTE, "route line (e.g. 'Dibawah Kulit' or '-')", cols=1)
    route = _blank_if_none(route_row.columns[0])

    text_rows = take_more(_TEXT)
    how = [r for r in text_rows if r.top - route_row.top < _HOW_TO_USE_BAND]
    notes = [r for r in text_rows if r.top - route_row.top >= _HOW_TO_USE_BAND]
    how_to_use = " ".join(r.columns[0] for r in how)
    notes_text = " ".join(r.columns[0] for r in notes)

    ind_rows = [take(_INDICATION, "indication line (or '-')", cols=1), *take_more(_INDICATION)]
    indication = _blank_if_none(" ".join(r.columns[0] for r in ind_rows))

    supply = take(_SMALL, "supply period and quantity")
    if len(supply.columns) not in (2, 3):
        raise unexpected(supply)
    period, quantity = supply.columns[0], supply.columns[1]
    price = supply.columns[2] if len(supply.columns) == 3 else ""
    if price and not price.startswith("RM"):
        raise unexpected(supply)

    footer = take(_WARNING, "warning line (UBAT TERKAWAL ...)")
    if len(footer.columns) not in (1, 2):
        raise unexpected(footer)
    warning = footer.columns[0]
    printed_at = footer.columns[1] if len(footer.columns) == 2 else ""

    if i < len(rows):
        raise unexpected(rows[i])

    return PhisLabel(
        page=page_no, facility=facility, patient_name=patient, ref_no=ref_no, clinic=clinic,
        ic_number=ic, drug=drug, dose_line=dose_line, route=route, how_to_use=how_to_use,
        notes=notes_text, indication=indication, period=period, quantity=quantity, price=price,
        warning=warning, printed_at=printed_at,
    )
