# LabelKita

*LabelKita* means "our label": one label for every patient, whatever their race, language or ability (OKU).

An offline Windows app that turns a label PDF saved from PhIS into labels a patient can understand:

- **Languages:** Chinese, Tamil, Semai (the original Malay stays in small type for the pharmacist to check)
- **Layouts:** Standard, Low vision (two large-print labels per medicine), Hearing impaired (pictures + short wording)

Patient details never leave the computer. Nothing is saved after printing.

## For pharmacists

1. **Install:** download `labelkita-<version>-windows.zip` from the [latest release](https://github.com/zar-iffs/labelkita/releases/latest), unzip it anywhere (Desktop or a USB stick) and run `LabelKita.exe`. No installer or admin rights needed.
2. **Use:** save the label PDF from PhIS, then drag it onto the window (one PDF at a time, so patients never get mixed up) or click the drop area. Choose the language and layout, check the preview, and click *Print*. Pick your label printer the first time; the app remembers it. Choose 8 x 6 cm for FiSiCien printers.
3. **New wording:** if the label has wording the app hasn't seen, it asks for a translation before printing. Only fill this in if you speak that language. Your entry is used straight away and is shown as *not yet verified* until a verifier checks it.
4. **Contribute (pen icon):** add words or SVG pictograms, then *Export my contributions* and send the zip to the phrase list keeper.
5. **Updates (i icon):** *Check for updates* downloads the latest phrase list and pictograms. It sends nothing about you or your patients.
6. **Help (? icon):** how it works and FAQ.

Fully blind patients: keep using the LUMOKU QR label for now.

## For the phrase list keeper

The phrase list is `src/labelkita/data/phrases.csv` (opens in Excel; keep UTF-8). Columns:
`kind` (unit, phrase, indication, warning, template), `key` (the Malay wording exactly as on the PhIS label), `zh`, `ta`, `sem`, `plain_ms` (short plain Malay for the hearing layout), `pictograms` (names separated by `;`), `added_by`, `verified_by` (empty = not yet verified).
Templates use `{dose}`, `{unit}`, `{tpd}` (times per day) and `{x}`.

To publish: merge exported additions into the CSV, set the new version in `src/labelkita/__init__.py`, commit to `main`, then on GitHub open **Releases > Draft a new release**, create a tag matching the version (e.g. `v0.2.0`) and publish. GitHub Actions checks the tag matches the app version, runs the tests, builds the Windows app and attaches `labelkita-0.2.0-windows.zip` and `labelkita-data.zip` to the release. Releases must be public for the app to download them (see `UPDATE_REPO` in `src/labelkita/updates.py`).

## For developers

    python -m venv .venv
    .venv/bin/pip install -e ".[dev]"
    QT_QPA_PLATFORM=offscreen .venv/bin/pytest
    python -m labelkita.devpreview tests/fixtures/sample-3-meds.pdf --out out/   # PNGs of every layout (fake data only)
    pyinstaller build/labelkita.spec --noconfirm --distpath dist --workpath build/out

Fonts: Noto Sans, Noto Sans Tamil, Noto Sans CJK (SIL Open Font License, see `src/labelkita/fonts/`).
