"""Merge a pharmacist's "Export my contributions" zip into the main phrase list.

    python scripts/merge_contributions.py my-contributions.zip            # show what would change
    python scripts/merge_contributions.py my-contributions.zip --apply    # change the files

Every merged word is marked not yet verified. A verified word in the main list is never
changed: a different contribution for it is listed for you to review by hand. New SVG
pictograms are copied in; one whose name is taken by a different picture is listed, not copied.
Review the result with `git diff`, then commit and open a pull request as usual.
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from labelkita.phrases import COLUMNS, merge_contributions  # noqa: E402

DATA = ROOT / "src" / "labelkita" / "data"
MAX_SVG_BYTES = 500_000


def _svg_problem(data: bytes) -> str | None:
    text = data.decode("utf-8", errors="replace")
    if len(data) > MAX_SVG_BYTES:
        return "larger than 500 KB"
    if "<svg" not in text:
        return "not an SVG image"
    lowered = text.casefold()
    if "<script" in lowered or "<!entity" in lowered or "<foreignobject" in lowered:
        return "contains scripts or other content a pictogram should not have"
    return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export", type=Path, help="the zip (or local_phrases.csv) a pharmacist sent")
    ap.add_argument("--apply", action="store_true", help="write the changes (default: only report)")
    ap.add_argument("--data", type=Path, default=DATA, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    pictures: dict[str, bytes] = {}
    if a.export.suffix.lower() == ".zip":
        with zipfile.ZipFile(a.export) as z:
            names = z.namelist()
            if "local_phrases.csv" not in names:
                print("This zip has no local_phrases.csv. Is it an export from Contribute?")
                return 1
            csv_text = z.read("local_phrases.csv").decode("utf-8-sig")
            for n in names:
                if n.startswith("pictograms/") and n.lower().endswith(".svg") and "/" not in n[11:]:
                    pictures[Path(n).name] = z.read(n)
    else:
        csv_text = a.export.read_text(encoding="utf-8-sig")

    contrib = list(csv.DictReader(io.StringIO(csv_text)))
    master_path = a.data / "phrases.csv"
    master_text = master_path.read_text(encoding="utf-8-sig")
    rows, report = merge_contributions(list(csv.DictReader(io.StringIO(master_text))), contrib)

    pic_dir = a.data / "pictograms"
    pic_new, pic_same, pic_skip = [], [], []
    for name, data in sorted(pictures.items()):
        problem = _svg_problem(data)
        target = pic_dir / name
        if problem:
            pic_skip.append(f"{name} ({problem})")
        elif target.exists() and target.read_bytes() == data:
            pic_same.append(name)
        elif target.exists():
            pic_skip.append(f"{name} (a different picture already has this name; rename it and add by hand)")
        else:
            pic_new.append(name)

    sections = [
        ("New words, added as not yet verified", report["added"]),
        ("Unverified words updated, still not yet verified", report["updated"]),
        ("Already in the main list, nothing to do", report["same"]),
        ("NOT changed: the main list has a verified version that differs (review by hand)",
         report["verified_conflict"]),
        ("NOT added: sentence pattern is unsafe", report["rejected"]),
        ("New pictograms copied in", pic_new),
        ("Pictograms already in the main list", pic_same),
        ("Pictograms NOT copied", pic_skip),
    ]
    for title, items in sections:
        if items:
            print(f"{title} ({len(items)}):")
            for it in items:
                print(f"  - {it}")
    if not any(items for _, items in sections):
        print("The export is empty.")

    if not a.apply:
        print("\nNothing changed yet. Run again with --apply to write these changes.")
        return 0
    if report["added"] or report["updated"]:
        out = io.StringIO()
        w = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        master_path.write_text(out.getvalue(), encoding="utf-8", newline="")
    for name in pic_new:
        (pic_dir / name).write_bytes(pictures[name])
    print(f"\nUpdated {master_path}. Check it with git diff, then commit.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
