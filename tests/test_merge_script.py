import importlib.util
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("merge_contributions", ROOT / "scripts" / "merge_contributions.py")
merge = importlib.util.module_from_spec(spec); spec.loader.exec_module(merge)

HEADER = "kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n"
SVG = b"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 10'><circle cx='5' cy='5' r='4'/></svg>"


def _setup(tmp_path):
    data = tmp_path / "data"; (data / "pictograms").mkdir(parents=True)
    (data / "phrases.csv").write_text(HEADER + "phrase,old,O,,,,,x,v\n", encoding="utf-8")
    (data / "pictograms" / "taken.svg").write_bytes(SVG)
    z = tmp_path / "my-contributions.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("local_phrases.csv", HEADER + "phrase,dengan air,用水送服,,,,with_water,ph1,\n")
        f.writestr("pictograms/with_water.svg", SVG)
        f.writestr("pictograms/taken.svg", SVG.replace(b"r='4'", b"r='3'"))
        f.writestr("pictograms/evil.svg", b"<svg><script>alert(1)</script></svg>")
    return data, z


def test_dry_run_changes_nothing(tmp_path, capsys):
    data, z = _setup(tmp_path)
    before = (data / "phrases.csv").read_bytes()
    assert merge.main([str(z), "--data", str(data)]) == 0
    out = capsys.readouterr().out
    assert "dengan air" in out and "--apply" in out
    assert (data / "phrases.csv").read_bytes() == before and not (data / "pictograms" / "with_water.svg").exists()


def test_apply_merges_words_and_new_pictograms_only(tmp_path, capsys):
    data, z = _setup(tmp_path)
    assert merge.main([str(z), "--apply", "--data", str(data)]) == 0
    text = (data / "phrases.csv").read_text(encoding="utf-8")
    assert text == HEADER + "phrase,old,O,,,,,x,v\n" + "phrase,dengan air,用水送服,,,,with_water,ph1,\n"
    assert (data / "pictograms" / "with_water.svg").read_bytes() == SVG
    assert (data / "pictograms" / "taken.svg").read_bytes() == SVG          # not overwritten
    assert not (data / "pictograms" / "evil.svg").exists()
    out = capsys.readouterr().out
    assert "taken.svg (a different picture" in out and "evil.svg (contains scripts" in out


def test_real_phrase_list_round_trips_unchanged(tmp_path):
    data = tmp_path / "data"; (data / "pictograms").mkdir(parents=True)
    real = ROOT / "src" / "labelkita" / "data" / "phrases.csv"
    shutil.copy(real, data / "phrases.csv")
    z = tmp_path / "c.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("local_phrases.csv", HEADER + "phrase,kata baru ujian,新,,,,,ph1,\n")
    assert merge.main([str(z), "--apply", "--data", str(data)]) == 0
    assert (data / "phrases.csv").read_text(encoding="utf-8") == \
        real.read_text(encoding="utf-8") + "phrase,kata baru ujian,新,,,,,ph1,\n"
