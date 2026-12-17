"""LabelKita translation helper: offline Malay -> Chinese/Tamil suggestions.

Runs as its own small program next to a CTranslate2 model, so the main app stays small and
nothing is sent off the computer. LabelKita starts it and talks to it one JSON line at a time:

    in:  {"text": "Sila ambil ubat SELEPAS makan", "targets": ["zh", "ta"]}
    out: {"zh": "...", "ta": "..."}            (or {"error": "..."})

The first line it prints is {"ready": true, "model": "<name>"} once the model is loaded.
Only short phrase-list wording is ever passed in, never patient details.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _here() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent


class Translator:
    def __init__(self, model_dir: Path, threads: int = 0):
        import ctranslate2
        import sentencepiece as spm

        self.info = json.loads((model_dir / "labelkita-model.json").read_text(encoding="utf-8"))
        self.sp = spm.SentencePieceProcessor(model_file=str(model_dir / self.info.get("spm", "sentencepiece.bpe.model")))
        self.model = ctranslate2.Translator(str(model_dir), device="cpu", compute_type="int8",
                                            inter_threads=1, intra_threads=threads)

    def _sentence_case(self, text: str) -> str:
        # MyPhIS shouts key words (SELEPAS, SEBELUM); the models read normal case better
        t = " ".join(text.split())
        return t[:1].upper() + t[1:].lower() if t else t

    def translate(self, text: str, targets: list[str]) -> dict[str, str]:
        src = self._sentence_case(text)
        codes = self.info["targets"]
        targets = [t for t in targets if t in codes]
        if not src or not targets:
            return {}
        tokens = self.sp.encode(src, out_type=str)
        source = [self.info["source"]] + tokens + ["</s>"]
        results = self.model.translate_batch(
            [source] * len(targets), target_prefix=[[codes[t]] for t in targets],
            beam_size=4, max_decoding_length=128, repetition_penalty=1.1)
        # NLLB lacks some Chinese characters and prints ⁇ for them. That is left in on purpose: a visible
        # gap tells the pharmacist a word is missing, where forcing a guess gave fluent wrong words in tests.
        out = {}
        for t, r in zip(targets, results):
            hyp = [x for x in r.hypotheses[0][1:] if x not in ("</s>",)]
            out[t] = self._tidy(self.sp.decode(hyp), src)
        return out

    @staticmethod
    def _tidy(text: str, src: str) -> str:
        text = text.strip()
        # labels don't end with a full stop unless the Malay did
        if not src.rstrip().endswith((".", "!", "?")):
            text = text.rstrip(" .。")
        return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", type=Path, default=_here() / "model")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--text", help="translate one phrase and exit (for testing)")
    a = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8")
    try:
        tr = Translator(a.model, a.threads)
    except Exception as e:  # noqa: BLE001 - report any load failure to the app as one line
        print(json.dumps({"error": f"Could not load the translation model: {e}"}), flush=True)
        return 1
    if a.text:
        print(json.dumps(tr.translate(a.text, list(tr.info["targets"])), ensure_ascii=False), flush=True)
        return 0
    print(json.dumps({"ready": True, "model": tr.info.get("name", "")}), flush=True)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            reply = tr.translate(str(req.get("text", ""))[:500], list(req.get("targets") or []))
        except Exception as e:  # noqa: BLE001
            reply = {"error": str(e)}
        print(json.dumps(reply, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
