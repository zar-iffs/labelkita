# LabelKita

*LabelKita* means "our label": one label for every patient, whatever their race, language or ability (OKU).

An offline Windows app that turns a label PDF saved from MyPhIS into labels a patient can understand:

- **Languages:** Chinese, Tamil, Semai (the original Malay stays in small type for the pharmacist to check)
- **Layouts:** Standard (big dose line and pictures; also for deaf patients who read), Low vision (two large-print labels per medicine). Blind patients and deaf patients who use sign language (BIM): the LUMOKU link opens KKM's LUMOKU site.

Patient details never leave the computer. Nothing is saved after printing.

## LabelKita 2.0 (picture labels for low literacy)

A second app in this repository: `src/labelkita2/`, exe `LabelKita2.exe`. Same workflow (drop one MyPhIS PDF, check, print, all offline), but one fixed label: MyPhIS's Malay words in large print, two labels per medicine, **USP pictograms only**, no translation and no layout or pictogram choices. Where USP has no picture for an instruction, the label keeps the words and the screen marks it in yellow so the pharmacist explains it at the counter. Label 1 shows USP's picture of what the medicine is for (blood pressure, lungs, heart, headache, stomach) beside the indication. Labels are 9 × 6 cm only.

- **USP pictograms:** never in this repository or its downloads. On first launch each computer imports its own GIF zip from USP (the screen lists the steps).
- **Own folder:** settings and USP pictures live in `%APPDATA%\LabelKita2`, apart from the 0.1.x app's.
- **Versions:** 2.0.0, 2.0.1 and so on, in `src/labelkita2/__init__.py`. The 0.1.x app keeps its own numbers.
- **Releases:** only with *Actions > release2 > Run workflow*. It publishes tag `v2.x.y` with `labelkita2-<version>-windows.zip` and never marks it "latest", because the 0.1.x app reads the latest release for its own updates. Don't publish 2.0 releases by hand. Every push also builds a test copy (`labelkita2-portable-windows` under the run's Artifacts).
- **Developers:** `python -m labelkita2.app`; fit check `python scripts/check_ui_fit_2.py --screen 1366x768 --scale 1.5`. Design and plan: `docs/superpowers/specs/2026-12-17-labelkita-2-design.md`, `docs/superpowers/plans/2026-12-17-labelkita-2.md`.

## For pharmacists

1. **Install:** download `labelkita-<version>-windows.zip` from the [latest release](https://github.com/zar-iffs/labelkita/releases/latest), unzip it anywhere (Desktop or a USB stick) and run `LabelKita.exe`. No installer or admin rights needed.
2. **Use:** save the label PDF from MyPhIS, then drag it onto the window (one PDF at a time, so patients never get mixed up) or click the drop area. Choose the language and layout, check the preview, and click *Print*. Pick your label printer the first time; the app remembers it. Choose 8 x 6 cm for FiSiCien printers.
3. **New wording:** if the label has wording the app hasn't seen, it asks for a translation before printing. Only fill this in if you speak that language. Your entry is used straight away and is shown as *not yet verified* until a verifier checks it.
4. **Contribute (pen icon):** add words or SVG pictograms, then *Export my contributions* and send the zip to the phrase list keeper.
5. **Updates (i icon):** *Check for updates* downloads the latest phrase list and pictograms. It sends nothing about you or your patients.
6. **Help (? icon):** how it works and FAQ.

Fully blind patients: keep using the LUMOKU QR label for now.

## For the phrase list keeper

The phrase list is `src/labelkita/data/phrases.csv` (opens in Excel; keep UTF-8). Columns:
`kind` (unit, phrase, indication, warning, template), `key` (the Malay wording exactly as on the MyPhIS label), `zh`, `ta`, `sem`, `plain_ms` (short plain Malay), `pictograms` (names separated by `;`), `added_by`, `verified_by` (empty = not yet verified).
Templates use `{dose}`, `{unit}`, `{tpd}` (times per day) and `{x}`.

When a pharmacist sends you their *Export my contributions* zip (it holds only the new or changed words and their own SVG pictograms, never patient data), merge it with:

    python scripts/merge_contributions.py my-contributions.zip           # report only, changes nothing
    python scripts/merge_contributions.py my-contributions.zip --apply   # write the changes

Merged words are marked not yet verified. A verified word is never overwritten; the report lists any that differ so you can decide by hand. New pictograms are copied in, but one whose name is already used by a different picture is skipped. Check the result with `git diff`.

To publish: set the new version in `src/labelkita/__init__.py` and merge to `main`. GitHub Actions sees there is no release for that version yet, runs the tests, builds the Windows app and publishes release `v<version>` with `labelkita-<version>-windows.zip` and `labelkita-data.zip` attached. Releases must be public for Check for updates to see them (see `UPDATE_REPO` in `src/labelkita/updates.py`).

## For developers

    python -m venv .venv
    .venv/bin/pip install -e ".[dev]"
    QT_QPA_PLATFORM=offscreen .venv/bin/pytest
    python -m labelkita.devpreview tests/fixtures/sample-3-meds.pdf --out out/   # PNGs of every layout (fake data only)
    pyinstaller build/labelkita.spec --noconfirm --distpath dist --workpath build/out

Fonts: Noto Sans, Noto Sans Tamil, Noto Sans CJK (SIL Open Font License, see `src/labelkita/fonts/`).
