"""Package the phrase list and pictograms into labelkita-data.zip for a GitHub release."""
import sys
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "labelkita" / "data"


def main(out: str = "dist/labelkita-data.zip") -> None:
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(DATA / "phrases.csv", "phrases.csv")
        for svg in sorted((DATA / "pictograms").glob("*.svg")):
            z.write(svg, f"pictograms/{svg.name}")
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
