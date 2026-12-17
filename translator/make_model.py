"""Convert a Hugging Face model to the CTranslate2 folder the helper reads (run in CI)."""
import json, shutil, subprocess, sys
from pathlib import Path

MODELS = {
    "nllb-600m": ("facebook/nllb-200-distilled-600M", "nllb"),
    "nllb-1.3b": ("facebook/nllb-200-distilled-1.3B", "nllb"),
    "m2m100-418m": ("facebook/m2m100_418M", "m2m"),
}
CODES = {"nllb": ("zsm_Latn", {"zh": "zho_Hans", "ta": "tam_Taml"}),
         "m2m": ("__ms__", {"zh": "__zh__", "ta": "__ta__"})}
LICENCE = {"nllb": "CC-BY-NC-4.0 (non-commercial use only), Meta AI, https://github.com/facebookresearch/fairseq/tree/nllb",
           "m2m": "MIT, Meta AI, https://github.com/facebookresearch/fairseq/tree/main/examples/m2m_100"}

name, out = sys.argv[1], Path(sys.argv[2])
repo, style = MODELS[name]
subprocess.check_call(["ct2-transformers-converter", "--model", repo, "--output_dir", str(out),
                       "--quantization", "int8", "--force"])
from huggingface_hub import hf_hub_download  # noqa: E402
spm = "sentencepiece.bpe.model"
shutil.copy(hf_hub_download(repo, spm), out / spm)
src, targets = CODES[style]
(out / "labelkita-model.json").write_text(json.dumps(
    {"name": name, "hf_repo": repo, "source": src, "targets": targets, "spm": spm, "licence": LICENCE[style]},
    indent=1), encoding="utf-8")
size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 2**20
print(f"::notice title={name}::model folder {size:.0f} MB")
