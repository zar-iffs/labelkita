"""Developer helper: render every language x layout for a (fake-data) PDF to PNG files.

    python -m labelkita.devpreview tests/fixtures/sample-3-meds.pdf --out out/

Only for test fixtures. The app itself never writes patient data to disk.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

from .layout import DoesNotFit, LabelSize, layout_label
from .model import Language, Layout, UnknownPhrases
from .phis_reader import read_phis_pdf
from .phrases import MASTER_PATH, PhraseTable
from .render import render_preview
from .translate import build_labels


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("--out", type=Path, default=Path("out"))
    ap.add_argument("--dpi", type=int, default=300)
    a = ap.parse_args(argv)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    a.out.mkdir(parents=True, exist_ok=True)
    labels = read_phis_pdf(a.pdf)
    table = PhraseTable.load(MASTER_PATH, None)
    for lang in Language:
        for layout in Layout:
            try:
                contents = build_labels(labels, lang, layout, table)
            except UnknownPhrases as e:
                print(f"{lang.value}/{layout.value}: skipped, {e}")
                continue
            for i, c in enumerate(contents, 1):
                try:
                    img = render_preview(layout_label(c, LabelSize.STANDARD_90x60), a.dpi)
                except DoesNotFit as e:
                    print(f"{lang.value}/{layout.value}/{i}: {e}")
                    continue
                img.save(str(a.out / f"{lang.value}_{layout.value}_{i}.png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
