# LabelKita Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A portable, offline Windows app that turns a MyPhIS label PDF into translated (Chinese, Tamil, Semai) and/or accessible (low vision, hearing impaired) labels and prints them on the existing 9 x 6 cm label printer.

**Architecture:** Read the MyPhIS PDF's text by field labels, split each instruction into slots (dose, unit, frequency, timing, indication), look each slot up in a pharmacist-maintained phrase table, then lay out and render the new label(s) with Qt, which also provides the GUI, preview and printing. Phrase data updates come from a GitHub release; patient data never leaves memory.

**Tech Stack:** Python 3.12, pdfplumber (read PDF), PySide6 (GUI, text shaping for Chinese/Tamil, PDF/print output, SVG pictograms), Noto Sans / Noto Sans SC / Noto Sans Tamil fonts (bundled, OFL), pytest + pytest-qt, PyInstaller (portable folder build).

**Spec:** `/mnt/project-files/plans/2026-12-02-label-modifier-design.md`

**Test input:** `/mnt/project-files/samples/sample-patient-3-medications.pdf` (copied into the repo as `tests/fixtures/sample-3-meds.pdf`). Fake data in a MyPhIS-like layout: 3 pages, one label per page, 255.1 x 170.1 pt (90 x 60 mm), selectable text.

## Global Constraints

- Fully offline. The only network call is the user-triggered "Check for updates", and it never sends patient data.
- Patient data held in memory only. No patient data in files, temp files, logs or crash reports. Rendering for print/preview stays in memory.
- The output label replaces the MyPhIS label: every MyPhIS field appears on the output (for low vision, across labels 1 and 2 together).
- Label size 90 x 60 mm by default; 80 x 60 mm for FiSiCien printers (a setting).
- Never guess a translation. Any slot missing from the phrase table blocks printing until a pharmacist adds an entry.
- Doses, counts, frequencies, quantities and dates on the output must equal the MyPhIS values exactly.
- Drug names are copied unchanged from MyPhIS.
- Braille and fully blind patients are out of scope.
- Portable app: runs from a folder with no installer and no admin rights.
- Languages: Malay (source), Chinese (Simplified), Tamil, Semai (Latin script). Layouts: standard, low vision (2 labels per drug), hearing impaired. Any language combines with any layout.

## Review Focus

1. **A real MyPhIS PDF that differs from the sample** (other wording, extra lines, a wrapped drug name, a field missing). Expected: the app names the label and the field it couldn't read and refuses to print that label. Never a partial label. Pinned in Task 1.
2. **Instructions outside the simple pattern** ("Ambil ½ biji…", "Ambil 5 ml…", "Ambil 2 biji 3 kali sehari", "bila perlu", or an extra free-text line). Expected: numbers carried exactly; any wording not in the table is asked about, not dropped. Pinned in Task 2.
3. **Text too long for the label** (long drug name, Tamil instructions in large print). Expected: text shrinks to a set minimum size; below that the app warns and won't print. Never clipped or overlapping. Pinned in Task 4.
4. **A PDF with several labels where only some phrases are unknown.** Expected: all unknown phrases across all labels are collected and asked about in one go before anything prints. Pinned in Task 3.
5. **An update that conflicts with local entries, or no internet.** Expected: verified master entries win; local unverified entries for other phrases survive; offline shows a plain message and nothing changes. Pinned in Task 6.

---

## File Structure

```
labelkita/
  src/labelkita/
    model.py          # dataclasses shared by all tasks
    phis_reader.py    # MyPhIS PDF -> list[PhisLabel]
    instruction.py    # instruction text -> InstructionSlots
    phrases.py        # phrase table load/merge/lookup/add/export
    translate.py      # PhisLabel + language + layout -> list[LabelContent]
    layout.py         # LabelContent -> positioned text/pictogram boxes (fit logic)
    render.py         # boxes -> QPainter (PDF bytes in memory, preview image, printer)
    updates.py        # check/download/apply GitHub release data
    gui/main_window.py, gui/unknown_phrases_dialog.py, gui/about_dialog.py
    app.py            # entry point
  data/phrases.csv            # master table (shipped, updated by releases)
  data/pictograms/*.svg       # in-house pictogram set
  fonts/                      # Noto fonts + OFL.txt
  tests/fixtures/sample-3-meds.pdf, tests/fixtures/phrases-test.csv
  tests/test_*.py
  build/labelkita.spec         # PyInstaller
```

Local user data (not in the repo): `%APPDATA%\LabelKita\local_phrases.csv` and `settings.json`. Neither holds patient data.

## Shared model (`src/labelkita/model.py`, written in Task 1)

```python
@dataclass(frozen=True)
class PhisLabel:
    page: int                 # 1-based page in the source PDF
    facility_name: str; facility_address: str
    patient_name: str; ic_number: str; rn: str
    drug: str                 # e.g. "METFORMIN HCL 500MG TABLET", unchanged
    instruction_lines: list[str]   # e.g. ["Ambil 1 biji 2 kali sehari", "selepas makan"]
    indication: str           # text after "Untuk ", e.g. "kencing manis"
    quantity: str             # e.g. "60 biji"
    date: str                 # "02/12/2026"
    prepared_by: str
    warning: str              # e.g. "JAUHKAN DARIPADA KANAK-KANAK"

@dataclass(frozen=True)
class InstructionSlots:
    dose: str        # "1", "½", "5" exactly as in MyPhIS
    unit: str        # "biji", "ml", "sudu", ...
    times_per_day: str | None   # "2"; None for e.g. "bila perlu"
    phrases: list[str]          # remaining phrases to look up, e.g. ["selepas makan"]

class Language(Enum): MALAY="ms"; CHINESE="zh"; TAMIL="ta"; SEMAI="sem"
class Layout(Enum): STANDARD="standard"; LOW_VISION="low_vision"; HEARING="hearing"

@dataclass(frozen=True)
class PhraseEntry:
    key: str; kind: str        # kind: "unit" | "phrase" | "indication" | "warning" | "template"
    zh: str; ta: str; sem: str; plain_ms: str
    pictograms: list[str]      # svg file stems
    added_by: str; verified_by: str   # verified_by "" = not yet verified
    source: str                # "master" | "local"

@dataclass(frozen=True)
class LabelContent:           # one physical label
    lines: list[tuple[str, str]]   # (role, text); roles: facility, address, patient, ic_rn, drug,
                                   # instruction, instruction_ms, indication, quantity_date, prepared_by, warning
    pictograms: list[str]
    unverified: bool               # true if any entry used is not verified
    language: Language; layout: Layout

class ReadError(Exception): ...        # message names page and field
class UnknownPhrases(Exception):
    def __init__(self, missing: list[tuple[str, str, Language]]): ...   # (kind, key, language)
```

---

### Task 1: Repo, model and MyPhIS PDF reader

**Files:**
- Create: `pyproject.toml`, `src/labelkita/model.py`, `src/labelkita/phis_reader.py`, `tests/test_phis_reader.py`, `tests/fixtures/sample-3-meds.pdf`, `.gitignore`, `README.md`

**Interfaces:**
- Produces: `read_phis_pdf(path: Path) -> list[PhisLabel]`; raises `ReadError`. The model dataclasses above.

- [ ] **Step 1: Set up the repo** with `pyproject.toml` (deps: pdfplumber, PySide6; dev: pytest, pytest-qt), src layout, and the sample PDF copied to `tests/fixtures/`. `pip install -e .[dev]` succeeds.
- [ ] **Step 2: Write failing tests**

```python
def test_reads_three_labels():
    labels = read_phis_pdf(FIX / "sample-3-meds.pdf")
    assert [l.drug for l in labels] == ["METFORMIN HCL 500MG TABLET", "SIMVASTATIN 20MG TABLET", "OMEPRAZOLE 20MG KAPSUL"]

def test_reads_all_fields_of_first_label():
    l = read_phis_pdf(FIX / "sample-3-meds.pdf")[0]
    assert (l.patient_name, l.ic_number, l.rn) == ("ALI BIN CONTOH", "000101-00-0001", "RN0000001")
    assert l.instruction_lines == ["Ambil 1 biji 2 kali sehari", "selepas makan"]
    assert (l.indication, l.quantity, l.date) == ("kencing manis", "60 biji", "02/12/2026")
    assert l.facility_name == "FARMASI KLINIK KESIHATAN CONTOH"
    assert l.prepared_by == "FARMASI CONTOH" and l.warning == "JAUHKAN DARIPADA KANAK-KANAK"

def test_missing_field_names_page_and_field(tmp_path):   # Review Focus 1
    pdf = make_pdf_without(tmp_path, "Kuantiti:")          # helper in conftest using reportlab-free Qt QPdfWriter
    with pytest.raises(ReadError, match=r"page 1.*Kuantiti"):
        read_phis_pdf(pdf)

def test_page_without_text_is_reported(tmp_path):
    with pytest.raises(ReadError, match="no readable text"):
        read_phis_pdf(blank_pdf(tmp_path))

def test_wrapped_drug_name_is_joined(tmp_path):            # Review Focus 1
    pdf = make_pdf_with_drug_lines(tmp_path, ["AMOXICILLIN/CLAVULANATE", "625MG TABLET"])
    assert read_phis_pdf(pdf)[0].drug == "AMOXICILLIN/CLAVULANATE 625MG TABLET"
```

- [ ] **Step 3: Run** `pytest tests/test_phis_reader.py -v`. Expected: FAIL (import error).
- [ ] **Step 4: Implement `read_phis_pdf`.** Group words into lines by `top` (pdfplumber `extract_words`). Locate fields by their labels (`Nama:`, `No. KP:`, `RN:`, `Kuantiti:`, `Tarikh:`, `Disediakan oleh:`, `Untuk `), not by coordinates. Facility = first line, address = second. Drug = the bold lines between the patient block and the first line starting `Ambil`; instruction lines = from `Ambil` up to the `Untuk` line; warning = last line. Never read patient data from or to disk other than the input path.
- [ ] **Step 5: Run** `pytest tests/test_phis_reader.py -v`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: read MyPhIS label PDFs into structured labels`.

### Task 2: Instruction slots

**Files:** Create `src/labelkita/instruction.py`, `tests/test_instruction.py`

**Interfaces:**
- Consumes: `PhisLabel.instruction_lines`
- Produces: `parse_instruction(lines: list[str]) -> InstructionSlots`

- [ ] **Step 1: Write failing tests** (Review Focus 2)

```python
@pytest.mark.parametrize("lines, dose, unit, tpd, phrases", [
    (["Ambil 1 biji 2 kali sehari", "selepas makan"], "1", "biji", "2", ["selepas makan"]),
    (["Ambil 1 biji 1 kali sehari", "pada waktu malam"], "1", "biji", "1", ["pada waktu malam"]),
    (["Ambil ½ biji 2 kali sehari"], "½", "biji", "2", []),
    (["Ambil 5 ml 3 kali sehari", "selepas makan"], "5", "ml", "3", ["selepas makan"]),
    (["Ambil 2 biji bila perlu"], "2", "biji", None, ["bila perlu"]),
    (["Ambil 1 biji 1 kali sehari", "sebelum makan", "jangan kunyah"], "1", "biji", "1", ["sebelum makan", "jangan kunyah"]),
])
def test_parse(lines, dose, unit, tpd, phrases): ...

def test_unrecognised_first_line_keeps_whole_text_as_phrase():
    s = parse_instruction(["Sapu nipis pada kulit 2 kali sehari"])
    assert s.dose == "" and s.phrases == ["Sapu nipis pada kulit 2 kali sehari"]
```

- [ ] **Step 2: Run** `pytest tests/test_instruction.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** with one regex for the first line: `^Ambil (?P<dose>[\d½¼¾.\/]+) (?P<unit>\S+)(?: (?P<tpd>\d+) kali sehari)?(?: (?P<rest>.+))?$`. `rest` and each later line become phrases. A first line that doesn't match becomes a single phrase (so it must be in the table to print).
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: split instructions into dose, unit, frequency and phrases`.

### Task 3: Phrase table and translation

**Files:** Create `src/labelkita/phrases.py`, `src/labelkita/translate.py`, `data/phrases.csv`, `tests/fixtures/phrases-test.csv`, `tests/test_phrases.py`, `tests/test_translate.py`

**Interfaces:**
- Consumes: `PhisLabel`, `parse_instruction`
- Produces:
  - `PhraseTable.load(master: Path, local: Path | None) -> PhraseTable`
  - `PhraseTable.lookup(kind: str, key: str) -> PhraseEntry | None` (key matched case-insensitively, whitespace collapsed)
  - `PhraseTable.add_local(entry: PhraseEntry) -> None` (writes to local CSV)
  - `PhraseTable.export_local(dest: Path) -> int` (rows written)
  - `build_labels(labels: list[PhisLabel], lang: Language, layout: Layout, table: PhraseTable) -> list[LabelContent]`; raises `UnknownPhrases` listing every missing (kind, key, language) across all labels.

CSV columns: `kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by`. `pictograms` is `;`-separated. Templates are rows of kind `template` with keys `dose_line` and `quantity`, holding placeholders `{dose}`, `{unit}`, `{tpd}`, e.g. zh `每次{dose}{unit}，每天{tpd}次`.

- [ ] **Step 1: Write failing tests** using `phrases-test.csv` (fixture values, not real translations)

```python
def test_local_entry_overrides_unverified_master_but_not_verified(): ...
def test_lookup_ignores_case_and_extra_spaces():
    assert t.lookup("phrase", "Selepas  Makan").zh == "饭后"

def test_chinese_standard_label_carries_exact_numbers():   # anti-goal: wrong dose
    [c] = build_labels([metformin], Language.CHINESE, Layout.STANDARD, t)
    text = " ".join(x for _, x in c.lines)
    assert "每次1粒，每天2次" in text and "饭后" in text and "60" in text and "02/12/2026" in text
    assert ("instruction_ms", "Ambil 1 biji 2 kali sehari selepas makan") in c.lines
    assert ("drug", "METFORMIN HCL 500MG TABLET") in c.lines

def test_every_phis_field_present_standard_and_low_vision():
    for layout in Layout:
        out = build_labels([metformin], Language.TAMIL, layout, t)
        roles = {r for c in out for r, _ in c.lines}
        assert {"facility","address","patient","ic_rn","drug","instruction","indication","quantity_date","prepared_by","warning"} <= roles

def test_low_vision_gives_two_labels_split_as_spec():
    a, b = build_labels([metformin], Language.CHINESE, Layout.LOW_VISION, t)
    assert {"drug","indication"} <= {r for r,_ in a.lines} and "instruction" in {r for r,_ in b.lines}

def test_unknown_phrases_collected_across_all_labels():    # Review Focus 4
    with pytest.raises(UnknownPhrases) as e:
        build_labels([metformin, simvastatin, omeprazole], Language.SEMAI, Layout.STANDARD, t_missing_two)
    assert len(e.value.missing) == 2

def test_empty_translation_counts_as_unknown(): ...         # zh present, sem "" -> unknown for Semai
def test_unverified_flag_set_when_any_entry_unverified(): ...
def test_export_local_writes_only_local_rows(tmp_path): ...
```

- [ ] **Step 2: Run** `pytest tests/test_phrases.py tests/test_translate.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement `PhraseTable`** (csv module, UTF-8 with BOM accepted so Excel-edited files load) and **`build_labels`**. Malay language output uses `plain_ms` for the hearing layout and the original text otherwise. Quantity unit translated via the `unit` row; number copied verbatim. Hearing layout: plain short wording plus pictograms, instruction line first.
- [ ] **Step 4: Seed `data/phrases.csv`** with every unit, phrase, indication and warning in the sample PDF, plus common ones (`sebelum makan`, `selepas makan`, `bersama makanan`, `pada waktu pagi/malam`, `bila perlu`, `jangan kunyah`, `habiskan ubat`). Chinese and Tamil drafted, `verified_by` empty; Semai left empty for a native speaker. A test asserts every row has `kind` and `key` and no duplicate keys.
- [ ] **Step 5: Run** tests. Expected: PASS.
- [ ] **Step 6: Commit** `feat: phrase table and label content per language and layout`.

### Task 4: Layout and rendering

**Files:** Create `src/labelkita/layout.py`, `src/labelkita/render.py`, `fonts/*` (Noto Sans, Noto Sans SC, Noto Sans Tamil + OFL.txt), `data/pictograms/*.svg`, `tests/test_layout.py`, `tests/test_render.py`

**Interfaces:**
- Consumes: `LabelContent`
- Produces:
  - `LabelSize` enum: `STANDARD_90x60`, `FISICIEN_80x60` (mm)
  - `layout_label(c: LabelContent, size: LabelSize) -> PlacedLabel` (list of `(role, text, QRectF, point_size)` and pictogram rects); raises `DoesNotFit(role)`
  - `render_pdf_bytes(placed: list[PlacedLabel], size: LabelSize) -> bytes` (via `QPdfWriter` on a `QBuffer`, never a file)
  - `render_preview(placed: PlacedLabel, dpi: int) -> QImage`
  - `print_labels(placed: list[PlacedLabel], printer: QPrinter) -> None`

Sizes (my starting values, tune once printed): standard body 7 pt, min 5 pt; low vision instruction/drug 16 pt, min 12 pt; hearing instruction 10 pt, min 8 pt; pictograms 12 mm (low vision/hearing), 8 mm (standard). Low vision uses black text on white, bold, no text under 9 pt except the patient/facility block. Margins 2 mm.

- [ ] **Step 1: Write failing tests**

```python
def test_page_size_matches_label(qtbot):
    pdf = render_pdf_bytes([layout_label(zh_metformin, LabelSize.STANDARD_90x60)], LabelSize.STANDARD_90x60)
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        assert round(p.pages[0].width) == 255 and round(p.pages[0].height) == 170

def test_low_vision_produces_two_pages(qtbot): ...
def test_chinese_and_tamil_text_extractable_from_output(qtbot):   # fonts embedded
    assert "饭后" in text_of(render(zh_metformin)); assert ta_sample_word in text_of(render(ta_metformin))

def test_no_boxes_overlap_and_all_inside_label(): ...
def test_long_text_shrinks_but_not_below_minimum():           # Review Focus 3
    placed = layout_label(long_tamil_low_vision, LabelSize.STANDARD_90x60)
    assert all(ps >= 12 for role, _, _, ps in placed.texts if role == "instruction")
def test_text_that_cannot_fit_raises():
    with pytest.raises(DoesNotFit, match="drug"): layout_label(absurdly_long_drug, LabelSize.FISICIEN_80x60)
def test_render_writes_no_files(tmp_path, monkeypatch): ...   # chdir tmp_path, render, assert tmp_path empty
```

- [ ] **Step 2: Run** `pytest tests/test_layout.py tests/test_render.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement.** Load bundled fonts with `QFontDatabase.addApplicationFont` and use a font family fallback list (Noto Sans → Noto Sans SC → Noto Sans Tamil) so Qt shapes Tamil correctly. Fit each block with `QFontMetricsF.boundingRect` and word wrap, stepping down 0.5 pt to the role's minimum.
- [ ] **Step 4: Draw the pictogram set** as simple SVGs: `tablet`, `capsule`, `liquid_ml`, `morning`, `noon`, `evening`, `night`, `before_food`, `after_food`, `with_food`, `as_needed`, `do_not_chew`, `finish_course`, `keep_from_children`.
- [ ] **Step 5: Run** tests. Expected: PASS.
- [ ] **Step 6: Visual check.** Run `python -m labelkita.render tests/fixtures/sample-3-meds.pdf --all-combinations --out out/` (a dev-only helper that writes the fixture's fake data to PNGs) and send the PNGs to Zar to check the look and the Tamil rendering.
- [ ] **Step 7: Commit** `feat: lay out and render labels for all languages and layouts`.

### Task 5: Desktop app

**Files:** Create `src/labelkita/app.py`, `src/labelkita/gui/main_window.py`, `src/labelkita/gui/unknown_phrases_dialog.py`, `tests/test_gui.py`

**Interfaces:**
- Consumes: everything above.
- Produces: `main() -> int` (entry point `labelkita`).

Screen: "Open MyPhIS PDF" button (also drag and drop) → language dropdown (Malay, 中文, தமிழ், Semai) → layout dropdown (Standard, Low vision, Hearing impaired) → label size setting → real-size previews of every output label, with a yellow "Contains unverified translation" banner when needed → "Print" (Windows print dialog, remembers the last printer). When `build_labels` raises `UnknownPhrases`, the dialog lists each missing item with the Malay text and an input for the translation and pictograms, plus "Your name". Saving calls `add_local` and rebuilds. Closing the PDF clears all patient data from memory.

- [ ] **Step 1: Write failing tests** with pytest-qt: opening the fixture shows 3 previews; switching to low vision shows 6; an unknown Semai phrase opens the dialog, filling it in enables Print; a `ReadError` shows the message and Print stays disabled; closing the document empties the preview list.
- [ ] **Step 2: Run** `pytest tests/test_gui.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the window and dialog.
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: desktop app to open, preview and print labels`.

### Task 6: Sharing phrases and updates

**Files:** Create `src/labelkita/updates.py`, `src/labelkita/gui/about_dialog.py`, `tests/test_updates.py`

**Interfaces:**
- Produces:
  - `check_for_update(current: str, fetch=urlopen) -> UpdateInfo | None` (reads `https://api.github.com/repos/<owner>/<repo>/releases/latest`; `UpdateInfo(version, data_zip_url, app_zip_url, notes)`)
  - `apply_data_update(zip_bytes: bytes, data_dir: Path) -> None` (replaces `phrases.csv` and `pictograms/` atomically; local file untouched)

Data and app versions are tagged together (`vX.Y.Z`). The release has two assets: `labelkita-data.zip` and `labelkita-portable.zip`. The app applies data updates itself; for an app update it shows the notes and opens the download link (my call: self-replacing a running portable exe is fragile on locked-down PCs).

- [ ] **Step 1: Write failing tests** (Review Focus 5): newer verified master entry replaces older; local unverified entry for a different key survives; local entry for a key the update now verifies gives way to the master entry; `fetch` raising `URLError` returns a clear "No internet connection" result and changes nothing; a corrupt zip changes nothing; the request has no query string or body (nothing about the user is sent).
- [ ] **Step 2: Run** `pytest tests/test_updates.py -v`. Expected: FAIL.
- [ ] **Step 3: Implement** plus About dialog with version, "Check for updates" and "Export my additions" (saves the local CSV to a file of the user's choice to send to Zar).
- [ ] **Step 4: Run** tests. Expected: PASS.
- [ ] **Step 5: Commit** `feat: export local phrases and update phrase data from GitHub`.

### Task 7: Portable build and release

**Files:** Create `build/labelkita.spec`, `.github/workflows/release.yml`, update `README.md`

- [ ] **Step 1: PyInstaller one-folder build** (one-folder is flagged by antivirus far less than one-file) bundling `data/` and `fonts/`. Writable data goes to `%APPDATA%\LabelKita`, never next to the exe.
- [ ] **Step 2: GitHub Actions workflow** on tag `v*`: run `pytest`, build on `windows-latest`, attach `labelkita-portable.zip` and `labelkita-data.zip` to the release.
- [ ] **Step 3: Verify** by downloading the release zip on a Windows PC, unzipping to a USB stick or Desktop, opening the fixture PDF and printing one label per layout on the real printer. Expected: label lines up with the stock, nothing clipped.
- [ ] **Step 4: README** for pharmacists: unzip and run, how to add a phrase, how to export additions, how to update.
- [ ] **Step 5: Commit** `build: portable Windows release`.

---

## Before or during building, from Zar

- A GitHub repository for the project (I can create a private one in your account).
- Label printer model, for Task 7's print check (sample PDF already covers the reader).
- A native speaker to check Chinese, Tamil and Semai entries before real use; the app works with unverified entries meanwhile and shows the yellow banner.
