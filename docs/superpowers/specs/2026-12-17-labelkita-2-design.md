# LabelKita 2.0: picture labels for low literacy (design)

Date: 2026-12-17. Requested by Zar. Status: design for review. Name: LabelKita 2.0 (Zar, 2026-12-17).

## Why

Translation and its verification are too hard to roll out widely. A picture-led label serves the same patients more simply, in line with the aims of the USP and FIP pictogram work: patients with low literacy first, and patients with a language barrier as a side benefit, because pictures need no translation.

## What it is

A second Windows app built from the same repository as LabelKita. Same workflow: the pharmacist saves the label PDF from MyPhIS, drops it on the app, checks the preview and prints straight to the label printer. Everything stays on the computer (PDPA).

There is one output and no choices about it: today's LabelKita **Low vision** labels in **Malay** (the MyPhIS words, no translation), with **USP pictograms only**.

## Scope rule (Zar, 2026-12-17)

Every change discussed from now on is for LabelKita 2.0 only. The current app (0.1.x, which Zar calls 1.0) is left as it is unless Zar names it. In practice:
- Shared code may change only in ways that leave 0.1.x labels and screens exactly as they are: new behaviour sits behind options that only 2.0 turns on, and the existing 0.1.x tests must pass unchanged.
- The 0.1.x version number is not bumped and no 0.1.x release is published as part of this work.
- A shared MyPhIS reader fix reaches 0.1.x users only when Zar asks for a 0.1.x release.

## Goals

- One fixed label: two labels per medicine (label 1: what it is; label 2: how to take it), large type, USP pictures as big as the label allows.
- No language, layout or pictogram-set options anywhere.
- A tidier, more premium screen: drop one PDF, check, print.
- Every MyPhIS reader fix and USP mapping fix reaches both apps at once.

## Non-goals

- Translation, the phrase "not yet verified" flow, the unknown-wording dialog, Contribute, Suggest translation.
- LabelKita's own pictogram set and the dose grid drawing (never on these labels).
- FIP pictograms (Zar: USP only for now). The design leaves room to add another set later but builds nothing for it.
- Preview zoom (cards fill the width instead).
- Braille, blind patients (Help points to LUMOKU, as today).

## Anti-goals (a failure even if it works)

- A USP file in the repository, the build or a release (USP licence: no redistribution, no sublicensing).
- A picture that says more or other than the doctor's instruction.
- A label that silently loses MyPhIS wording or patient details.
- A 2.0.x release that breaks LabelKita's "Check for updates", or the other way round.
- Any cut-off text on screen (fit check must pass).

## Constraints

- USP licence (see project memory usp-pictograms.md): each pharmacy requests the GIF zip from USP with its own email and imports it. Images are drawn whole and unchanged, caption and (c) line included.
- Repo and releases are public; releases publish automatically from `main`.
- Windows 10/11, portable one-folder build, no installer, no admin rights.
- Screens 1280x720 to 1920x1080 at 100 to 200 % scaling.

## Approaches considered

1. **Same repo, second app (chosen by Zar, 2026-12-17).** New package next to `labelkita`, importing its reader, label builder, layout, renderer, USP and update code. Two exes, two downloads. One fix serves both apps; one test suite.
2. New separate repo, copied code. Clean split, but every MyPhIS reader fix must be made twice and the copies drift.
3. Long-lived branch. Quickest to start, but it drifts from `main` and the auto-release only runs from `main`.

## Decisions made

| Topic | Decision | By |
|---|---|---|
| Where the code lives | Same repo, second app | Zar |
| Where USP has no picture (e.g. plain "after meals") | Big Malay words only, and the preview flags it so the pharmacist explains it at the counter. No "nearest" USP picture, no LabelKita picture mixed in | Zar |
| Once a day | USP 67 "Take in the morning", unless the wording says petang/malam/sebelum tidur (Zar's existing rule) | Zar, earlier |
| Pictures | USP only, from each pharmacy's own import | Zar |
| Words | All MyPhIS Malay wording kept, as MyPhIS printed it (minus the existing `omit` rows) | Claude's call |
| Name and versions | "LabelKita 2.0"; versions 2.0.0, 2.0.1 and so on. Exe `LabelKita2.exe` | Zar (name, numbering); Claude (exe and folder names) |

## The labels

Built by the existing `build_labels(..., Language.MALAY, Layout.LOW_VISION, pictogram_set="usp")` with two changes, both behind a new option so LabelKita's own labels do not change:

1. **Morning rule for Malay.** Today `_one()` turns picture first off for Malay, so `_usp_schedule(once_morning=...)` is False and once-a-day medicines get no picture. LabelKita 2.0 passes the morning rule on. Malay words are never dropped (unlike picture first in other languages).
2. **Picture-led sizing.** Label 2 starts with pictures at 24 to 28 mm wide (prototype used floor 24, top 28) and lets the words shrink toward their minimums to make room. If words would go below their minimum, pictures step down one mm at a time to today's 15 mm floor; only then is the label refused (DoesNotFit), as today. Labels with three or more pictures keep one picture column (Zar rejected a 2x2 grid earlier).

Label 1 is unchanged (no pictures: pictures are for how to take only).

**No-picture flag.** For each medicine, LabelKita 2.0 lists the how-to-take wordings that LabelKita's own set can picture but USP cannot (for example "SELEPAS makan", "Boleh diambil SEBELUM ATAU SELEPAS makan"). The card shows an amber line: "“SELEPAS makan” has no USP picture. Explain it at the counter." Nothing is printed differently because of the flag.

Previews: `/mnt/project-files/previews/picture-app/proposed-labels-90x60.png` and `-80x60.png` (prototype, dummy data).

## The screens

Mock-ups at 1366x768: `/mnt/project-files/previews/picture-app/1-first-run-usp-import.png` to `4-settings.png`. Calm indigo light skin (dark skin kept, same palette as LabelKita).

- **Header:** logo, "LabelKita 2.0", one-line tagline, green "Offline" chip, three icon buttons: Help, Settings (gear), About.
- **First run (no USP pictures on this computer):** a single "Add your USP pictograms" card with three numbered steps (fill USP's form with your own email; open USP's email and download the GIF zip; import it here), a drop area for the zip and a "Choose zip…" button, and a link to USP's request form. The app cannot be used until the import succeeds. Text is in a scroll area (never a QMessageBox, per ui-fit.md).
- **Empty:** a large dashed drop card, "Drop the MyPhIS label PDF here", "One PDF at a time…", the three steps (Drop, Check, Print) below, and a quiet status line (USP pictures ready, label size, printer).
- **Labels loaded:** a slim bar with patient name, medicine and label counts, "Open another PDF" and "Clear". Below it, one card per medicine, two per row: number and drug name, then label 1 and label 2 side by side with a tick box each, and the amber no-picture flag when it applies. A sticky bar at the foot: "10 of 10 labels ticked · Select none", the label size and printer, and "Print 10 labels".
- **Settings dialog:** Label size (9 x 6 cm / 8 x 6 cm, note "for FiSiCien printers"), Printer, Indication tag (Outline / Black), USP pictograms (count, "Import again…"), Appearance (Light / Dark, "never changes the printed labels").
- **Help:** short how-to and FAQ for this app, including why some instructions have no picture, and the LUMOKU link for blind patients.
- **About:** version, Check for updates, USP copyright notice.
- **Errors and messages:** same rules as LabelKita (one PDF only, not a MyPhIS label, a label too long to fit). Shown in a message strip above the cards.

## Code shape

- New package `src/labelkita2/` with `app.py` (entry point) and `gui/` (main window, first-run card, medicine card, settings dialog, help, about). It imports from `labelkita` and never the other way round.
- Shared code stays in `labelkita`. Small, tested additions there: a builder option for the morning rule and picture-led sizing; a helper that returns the "no USP picture" wordings per medicine; printing and theme pieces moved out of `labelkita/gui/main_window.py` only where LabelKita 2.0 needs them.
- Own settings and USP folder: `%APPDATA%\LabelKita2\` (through the existing `user_dir()` hook), so the two apps never change each other's settings.
- Build: second PyInstaller spec `build/labelkita2.spec`, exe `LabelKita2.exe`, its own icon variant (logo with a small "2.0" badge).
- Version: `labelkita2.__version__`, starting at 2.0.0, separate from the 0.1.x line's `labelkita.__version__`. Both lines carry on: 0.1.x keeps translation; 2.0.x is the picture app.
- Releases: tag `v2.0.0`, `v2.0.1` and so on, release title "LabelKita 2.0.1", asset `labelkita2-<version>-windows.zip`.
- Keeping the two lines apart (important): the 0.1.x app compares version numbers, so if it ever saw 2.0.0 it would offer every 0.1.x user the picture app as an "update". Three guards: (1) 2.0.x releases are published with "make latest" off, so `releases/latest`, which 0.1.x reads (API and web fallback), keeps pointing at the newest 0.1.x release; (2) the 2.0.x asset name starts `labelkita2-`, which the 0.1.x pattern `labelkita-<ver>-windows.zip` never matches; (3) a test in CI fails if a 2.0.x release would be marked latest. The 0.1.x release job only ever publishes `v0.1.*` from `labelkita.__version__`, and the 2.0.x job only `v2.*` from `labelkita2.__version__`.
- LabelKita 2.0's own update check lists releases and picks the newest tag starting `v2.`. The phrase list (`labelkita-data.zip`) is shared: 2.0 downloads it from the newest 0.1.x release, so one phrase fix reaches both.
- Fit check: a separate `scripts/check_ui_fit_2.py` (so the 0.1.x script stays as it is) runs in CI next to the 0.1.x one.

## Left to the builder

- Exact widget structure, spacing and the compact rules for short screens, within the mock-ups and the fit check.
- How cards reflow below about 1100 px wide (one medicine per row is fine).
- Test names and fixture reuse.

## Open items (not blocking the build)

- Icon variant (Zar to check in the previews).
- A Windows print test on the real label printer, both sizes.
- Whether FIP pictograms are added later (separate decision).
