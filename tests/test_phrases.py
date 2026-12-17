import csv
from pathlib import Path

from labelkita.model import PhraseEntry
from labelkita.phrases import PhraseTable, MASTER_PATH
from conftest import FIX

MASTER = FIX / "phrases-test.csv"


def test_lookup_ignores_case_and_extra_spaces():
    t = PhraseTable.load(MASTER, None)
    assert t.lookup("phrase", "Selepas  Makan").zh == "饭后"
    assert t.lookup("phrase", "nope") is None
    assert t.lookup("phrase", "selepas makan").pictograms == ["after_food"]


def test_local_entry_overrides_unverified_master_but_not_verified(tmp_path):
    master = tmp_path / "m.csv"
    master.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n"
                      "phrase,a,M-A,,,,,x,\n"
                      "phrase,b,M-B,,,,,x,verifier\n", encoding="utf-8")
    local = tmp_path / "local.csv"
    t = PhraseTable.load(master, local)
    t.add_local(PhraseEntry(key="a", kind="phrase", zh="L-A", added_by="ph1"))
    t.add_local(PhraseEntry(key="b", kind="phrase", zh="L-B", added_by="ph1"))
    t2 = PhraseTable.load(master, local)  # survives reload
    assert t2.lookup("phrase", "a").zh == "L-A" and t2.lookup("phrase", "a").source == "local"
    assert t2.lookup("phrase", "b").zh == "M-B"


def test_add_local_replaces_same_key(tmp_path):
    local = tmp_path / "local.csv"
    t = PhraseTable.load(MASTER, local)
    t.add_local(PhraseEntry(key="new one", kind="phrase", zh="一"))
    t.add_local(PhraseEntry(key="New  One", kind="phrase", zh="二"))
    assert PhraseTable.load(MASTER, local).lookup("phrase", "new one").zh == "二"
    assert len(list(csv.DictReader(local.open(encoding="utf-8")))) == 1


def test_export_local_writes_only_local_rows(tmp_path):
    local = tmp_path / "local.csv"
    t = PhraseTable.load(MASTER, local)
    t.add_local(PhraseEntry(key="x", kind="phrase", zh="X", added_by="ph1"))
    dest = tmp_path / "export.csv"
    assert t.export_local(dest) == 1
    rows = list(csv.DictReader(dest.open(encoding="utf-8")))
    assert [r["key"] for r in rows] == ["x"] and rows[0]["added_by"] == "ph1"


def test_excel_bom_csv_loads(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_bytes(MASTER.read_text(encoding="utf-8").encode("utf-8-sig"))
    assert PhraseTable.load(p, None).lookup("unit", "biji").zh == "粒"


def test_shipped_master_table_is_well_formed():
    rows = list(csv.DictReader(MASTER_PATH.open(encoding="utf-8-sig")))
    assert rows and all(r["kind"] and r["key"] for r in rows)
    keys = [(r["kind"], " ".join(r["key"].split()).casefold()) for r in rows]
    assert len(keys) == len(set(keys))
    assert {"dose_line", "dose_line_no_freq", "indication"} <= {r["key"] for r in rows if r["kind"] == "template"}


def test_shipped_master_covers_sample_for_chinese_and_tamil():
    from labelkita.phis_reader import read_phis_pdf
    from labelkita.translate import build_labels
    from labelkita.model import Language, Layout
    labels = read_phis_pdf(FIX / "sample-3-meds.pdf")
    t = PhraseTable.load(MASTER_PATH, None)
    for lang in (Language.CHINESE, Language.TAMIL):
        assert build_labels(labels, lang, Layout.STANDARD, t)


def test_local_fills_a_language_the_verified_master_lacks(tmp_path):
    from labelkita.model import Language
    master = tmp_path / "m.csv"
    master.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n"
                      "phrase,a,M-A,,,,night,x,verifier\n", encoding="utf-8")
    t = PhraseTable.load(master, tmp_path / "local.csv")
    t.add_local(PhraseEntry(key="a", kind="phrase", zh="M-A", sem="L-SEM", pictograms=["night"], added_by="p"))
    assert t.resolve("phrase", "a", Language.SEMAI).sem == "L-SEM"
    assert not t.resolve("phrase", "a", Language.SEMAI).verified
    assert t.resolve("phrase", "a", Language.CHINESE).verified  # Chinese still uses the verified master


def test_pictograms_only_for_how_to_take():
    rows = list(csv.DictReader(MASTER_PATH.open(encoding="utf-8-sig")))
    assert all(not r["pictograms"] for r in rows if r["kind"] in ("unit", "warning", "indication"))


# The common indications drafted 2026-12-16 (Chinese and Tamil await native-speaker review).
COMMON_INDICATIONS = ['Darah tinggi', 'Kencing manis', 'Kolesterol tinggi', 'Sakit jantung', 'Cair darah', 'Angin ahmar', 'Gastrik', 'Sakit / Tahan sakit', 'Demam', 'Batuk', 'Selsema', 'Alahan', 'Asma / Lelah', 'Jangkitan kuman', 'Antibiotik/Jangkitan', 'Jangkitan kulat', 'Gatal kulit', 'Ekzema', 'Gout', 'Sakit sendi', 'Sembelit', 'Cirit-birit', 'Loya / Muntah', 'Buasir', 'Tiroid', 'Kurang darah', 'Vitamin / Suplemen', 'Sawan', 'Kemurungan', 'Susah tidur', 'Prostat', 'Bengkak / Buang air', 'Migrain / Sakit kepala', 'Ulser mulut', 'Hidung tersumbat', 'Sakit tekak', 'Mata kering', 'Jangkitan mata', 'Jangkitan telinga', 'Pencegahan']


def test_shipped_table_has_common_indications():
    from labelkita.model import Language
    from labelkita.phrases import norm
    t = PhraseTable.load(MASTER_PATH, None)
    for key in COMMON_INDICATIONS:
        for lang in (Language.CHINESE, Language.TAMIL):
            e = t.resolve("indication", key, lang)
            assert e is not None and e.text_for(lang), (key, lang)
    with MASTER_PATH.open(encoding="utf-8-sig", newline="") as f:
        seen = [(r["kind"], norm(r["key"])) for r in csv.DictReader(f)]
    assert len(seen) == len(set(seen)), "a phrase appears twice"


def test_export_leaves_out_words_the_main_list_already_has(tmp_path):
    master = tmp_path / "m.csv"
    master.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n"
                      "phrase,same,S,,,,after_food,x,\n"
                      "phrase,diff,D,,,,,x,\n", encoding="utf-8")
    local = tmp_path / "local.csv"
    t = PhraseTable.load(master, local)
    t.add_local(PhraseEntry(key="same", kind="phrase", zh="S", pictograms=["after_food"], added_by="ph1"))
    t.add_local(PhraseEntry(key="diff", kind="phrase", zh="D2", added_by="ph1"))
    t.add_local(PhraseEntry(key="new", kind="phrase", ta="N", added_by="ph1"))
    dest = tmp_path / "export.csv"
    assert t.export_local(dest) == 2
    assert [r["key"] for r in csv.DictReader(dest.open(encoding="utf-8"))] == ["diff", "new"]


def _rows(text):
    import io
    return list(csv.DictReader(io.StringIO("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n" + text)))


def test_merge_contributions_adds_updates_and_protects_verified():
    from labelkita.phrases import merge_contributions
    master = _rows("phrase,unverified,OLD,TA-OLD,,,,x,\n"
                   "phrase,verified,V,,,,,x,checker\n"
                   "phrase,same,S,,,,,x,\n")
    contrib = _rows("phrase,Unverified ,NEW,,,,after_food,ph1,someone\n"   # verified_by from export is dropped
                    "phrase,verified,OTHER,,,,,ph1,\n"
                    "phrase,same,S,,,,,ph1,\n"
                    "phrase,brand new,,TA-NEW,,,,ph2,\n"
                    "template,dose_line,每次{dose},,,,,ph1,\n")
    rows, rep = merge_contributions(master, contrib)
    by = {r["key"]: r for r in rows}
    assert [r["key"] for r in rows] == ["unverified", "verified", "same", "brand new"]
    assert by["unverified"]["zh"] == "NEW" and by["unverified"]["ta"] == "TA-OLD"   # other language kept
    assert by["unverified"]["pictograms"] == "after_food" and by["unverified"]["verified_by"] == ""
    assert by["unverified"]["added_by"] == "ph1"
    assert by["verified"]["zh"] == "V" and by["verified"]["verified_by"] == "checker"
    assert by["brand new"]["ta"] == "TA-NEW" and by["brand new"]["verified_by"] == ""
    assert rep["added"] == ["phrase: brand new"] and rep["updated"] == ["phrase: Unverified"]
    assert rep["same"] == ["phrase: same"] and rep["verified_conflict"][0].startswith("phrase: verified")
    assert rep["rejected"][0].startswith("template: dose_line")
