# LabelKita: Design

Date: 2026-12-02 · Owner: Zar · Status: updated with Zar's answers, for approval

## Why

Some patients leave the pharmacy counter without understanding how to take their medicine:

- **Language barrier.** A Mandarin-only patient who reads neither Malay nor English nods and walks away. The same applies to Tamil and Semai speakers.
- **Hearing or vision impairment.** KKM's current answer is LUMOKU / UDOKU (https://label.idqumc.com/): a Malay label generated from a drug database, with a QR code to a Malaysian Sign Language video, or a layout for phone screen readers. The weak point is the QR code. A vision-impaired patient has to find it, aim a phone at it and wait for a video. Many hearing-impaired patients can read and don't use sign language, so the video is not what they need.

The goal is a label the patient understands **by looking at it**, with no phone and no scanning.

## What it does

1. The pharmacist saves the label PDF from **MyPhIS** as they do today.
2. They open it in an **offline desktop tool** and pick the patient's need: Chinese, Tamil, Semai, low vision, or hearing impaired.
3. The tool rebuilds the label(s) with everything the MyPhIS label has (patient details, drug, strength, dose, frequency, timing, indication, pharmacy details) and shows a preview.
4. The pharmacist checks the preview and prints straight to the label printer.

Nothing leaves the PC. No internet is needed at any point (PDPA).

## Output per patient group

Label size is the same as LUMOKU: **9 x 6 cm** (8 x 6 cm on FiSiCien printers).

The new label **replaces** the MyPhIS label (no double-labelling), so every field on the MyPhIS label must appear on the output. For low vision, labels 1 and 2 together carry all MyPhIS fields.

**Needs can combine.** The pharmacist picks a language (Malay, Chinese, Tamil, Semai, more later) and, independently, an accessibility layout (standard, low vision, hearing impaired). E.g. Chinese + low vision gives two large-print labels in Chinese.

| Layout / language | Label design |
|---|---|
| Chinese (Mandarin) | Instructions in Simplified Chinese, large. Malay original kept alongside in small type so the pharmacist can check it. Pictograms. |
| Tamil | Same layout as Chinese, Tamil script. |
| Semai | Same layout, Semai in Latin script. |
| Low vision | **Two labels per drug.** Label 1: drug name + strength + indication. Label 2: how to take. Very large type, high contrast (black on white or white on black), pictograms. |
| Hearing impaired | Reads at a glance: pictograms plus short, plain wording. No QR, no phone. |
| Fully blind | Out of scope for now. Pharmacist keeps using the LUMOKU QR. |

Braille is excluded (already tested by KKM). Drug names stay as in MyPhIS (generic names are not translated).

## Approaches considered

- **A. Approved phrase list (chosen).** MyPhIS instructions come from a fixed set of Malay phrases. The tool holds a table mapping each phrase (and each frequency, timing and indication term) to Chinese, Tamil, Semai, a plain short version, and pictogram(s). A pharmacist checks each entry once. Output is predictable and auditable. If the tool meets a phrase not in the table it **stops and asks**, and never guesses.
- **B. Offline machine translation.** Handles any wording, but can occasionally get a dose or timing wrong, and the pharmacist often can't read the result to check it. Heavier install. Rejected for now; may be added later only for rare free-text notes, clearly marked.
- **C. Edit the MyPhIS PDF in place.** Rejected: large print and two-label layouts don't fit the original label.

Zar picked A because a wrongly translated dose is the failure that matters most.

## Key parts

1. **PDF reader.** Extracts the fields from a MyPhIS label PDF. MyPhIS labels have a fixed layout, so a layout-based parser is expected to work. If the PDF has no selectable text, OCR would be needed (to confirm with a sample).
2. **Phrase table.** A plain, editable file (e.g. spreadsheet/CSV) of Malay phrase → Chinese / Tamil / Semai / plain wording / pictogram ids, with "added by" and "verified by" columns. Editable without touching code.
   - **Adding at the counter:** when the tool meets an unknown phrase it stops. A pharmacist who speaks that language (e.g. a native Chinese or Tamil speaker) can add or amend the entry and print straight away. The entry is marked *local, not yet verified*.
   - **Verification:** dedicated verifiers (to be appointed, pending management approval) review entries and mark them verified. Until they're appointed, entries are reviewed as capacity allows.
   - **Sharing:** the master phrase table lives in a GitHub repository that Zar maintains. Users send their local additions to Zar (an "Export my additions" file). Zar merges and pushes. Every copy of the tool gets them through **About > Check for updates**, which downloads only the phrase table, pictograms and app updates. No patient data is ever sent. Local unshared additions are kept across updates.
3. **Label renderer.** Builds each label design at the exact label size, with bundled fonts that cover Chinese and Tamil script (e.g. Noto Sans SC, Noto Sans Tamil) so it never depends on fonts installed on the PC.
4. **Pictogram set.** A set of images for dose form, count, frequency, time of day, with/after/before food, and common warnings.
5. **Preview and print.** On-screen preview at real size; print to the label printer through the normal Windows printer driver, margins set for the label stock.

## Goals

- Pharmacist goes from MyPhIS PDF to printed label in under a minute.
- Every printed instruction comes from a verified phrase entry.
- Runs fully offline on a standard hospital Windows PC. The only network use is the optional "Check for updates", which never sends patient data.

## Non-goals

- Fully blind patients (LUMOKU QR remains the fallback).
- Braille.
- Connecting to MyPhIS directly; the PDF is the only input.
- Hosting anything online.

## Anti-goals (failure even if it works)

- Any label that shows a dose, frequency or timing different from the MyPhIS label.
- Silent fallback to Malay or to a guess when a phrase is unknown.
- Any patient data written outside the PC or kept after printing longer than needed.
- An install that hospital IT won't allow.

## Constraints

- Offline, local only (PDPA).
- Hospital PCs, Windows. A portable app (no installer) is acceptable to IT.
- Must print on the label printers already used for LUMOKU.

## Builder's calls (my proposals, not yet agreed)

- **Platform:** a Windows desktop app shipped as a single portable program (no admin install), written in Python. Reason: good PDF and font tooling, easy to package offline.
- **Semai spelling:** follow whatever the verifier/native speaker writes; one spelling per entry.
- **Updates:** phrase table updates come from the GitHub repo's latest release; a newer verified entry replaces an older one, and local unverified entries are kept unless the update has a verified version of the same phrase.
- **Pictograms:** start with a small in-house set (count, frequency, time of day, food timing, common warnings); swap in an official set later if one is licensed.
- **Storage:** patient data held in memory only; nothing saved after printing except an optional anonymous print count.
- **Phrase table format:** CSV/Excel so pharmacists can maintain it.

## Open items (needed at the start of building, not for this design)

- Sample MyPhIS PDFs (fake patient details) to confirm the layout and whether text is selectable.
- Label printer model(s) in use.
- Management approval for dedicated translation verifiers.
