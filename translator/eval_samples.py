"""Print suggestions for samples.txt as a markdown table (CI quality check)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from lk_translate import Translator  # noqa: E402

model = Path(sys.argv[1])
t0 = time.time(); tr = Translator(model); load = time.time() - t0
rows, t1 = [], time.time()
for line in (Path(__file__).parent / "samples.txt").read_text(encoding="utf-8").splitlines():
    if line.strip():
        r = tr.translate(line, ["zh", "ta"])
        rows.append(f"| {line} | {r.get('zh','')} | {r.get('ta','')} |")
per = (time.time() - t1) / max(len(rows), 1)
print(f"## {tr.info['name']} (load {load:.1f}s, {per:.2f}s per phrase)\n")
print("| Malay | Chinese | Tamil |\n|---|---|---|")
print("\n".join(rows))
