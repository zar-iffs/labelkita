import pytest

from labelkita.model import Language, Layout, UnknownPhrases
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import PhraseTable
from labelkita.translate import build_labels
from conftest import FIX

ALL_ROLES = {"facility", "address", "patient", "ic_rn", "drug", "dose", "indication",
             "quantity_date", "prepared_by", "warning"}


@pytest.fixture(scope="module")
def labels():
    return read_phis_pdf(FIX / "sample-3-meds.pdf")


@pytest.fixture
def t():
    return PhraseTable.load(FIX / "phrases-test.csv", None)


def text(c):
    return " ".join(x for _, x in c.lines)


def test_chinese_standard_label_carries_exact_numbers(labels, t):
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    assert ("dose", "每次1粒，每天2次") in c.lines and ("instruction", "饭后") in c.lines
    assert "每次1粒，每天2次" in text(c) and "饭后" in text(c)
    assert "60 biji" in text(c) and "02/12/2026" in text(c)
    assert ("instruction_ms", "Ambil 1 biji 2 kali sehari selepas makan") in c.lines
    assert ("drug", "METFORMIN HCL 500MG TABLET") in c.lines
    assert ("indication", "治疗：糖尿病") in c.lines
    assert "ALI BIN CONTOH" in text(c) and "000101-00-0001" in text(c) and "RN0000001" in text(c)


def test_pictograms_follow_table(labels, t):
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    assert c.pictograms == ["after_food"]


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_every_phis_field_present(labels, t, layout, lang):
    out = build_labels([labels[0]], lang, layout, t)
    assert ALL_ROLES <= {r for c in out for r, _ in c.lines}


def test_low_vision_gives_two_labels_split_as_spec(labels, t):
    a, b = build_labels([labels[0]], Language.CHINESE, Layout.LOW_VISION, t)
    ra, rb = {r for r, _ in a.lines}, {r for r, _ in b.lines}
    assert {"drug", "indication"} <= ra and "instruction" not in ra and "dose" not in ra
    assert "dose" in rb and "instruction" in rb and "drug" in rb  # label 2 still says which medicine it is
    assert "patient" in ra and "patient" in rb


def test_three_labels_low_vision_gives_six(labels, t):
    assert len(build_labels(labels, Language.CHINESE, Layout.LOW_VISION, t)) == 6


def test_unknown_phrases_collected_across_all_labels(labels, t):
    with pytest.raises(UnknownPhrases) as e:
        build_labels(labels, Language.SEMAI, Layout.STANDARD, t)
    assert sorted(e.value.missing) == sorted([("phrase", "pada waktu malam", Language.SEMAI),
                                              ("indication", "gastrik", Language.SEMAI)])


def test_missing_entry_is_unknown_not_guessed(labels, tmp_path):
    p = tmp_path / "m.csv"
    p.write_text((FIX / "phrases-test.csv").read_text(encoding="utf-8").replace("phrase,selepas makan", "phrase,zzz"),
                 encoding="utf-8")
    with pytest.raises(UnknownPhrases) as e:
        build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(p, None))
    assert e.value.missing == [("phrase", "selepas makan", Language.CHINESE)]


def test_unrecognised_instruction_must_be_in_table(t):
    from dataclasses import replace
    lab = read_phis_pdf(FIX / "sample-3-meds.pdf")[0]
    odd = replace(lab, instruction_lines=["Sapu nipis 2 kali sehari"])
    with pytest.raises(UnknownPhrases) as e:
        build_labels([odd], Language.CHINESE, Layout.STANDARD, t)
    assert ("phrase", "Sapu nipis 2 kali sehari", Language.CHINESE) in e.value.missing


def test_unverified_flag_set_when_any_entry_unverified(labels, tmp_path):
    p = tmp_path / "m.csv"
    p.write_text((FIX / "phrases-test.csv").read_text(encoding="utf-8").replace("after_food,test,tester", "after_food,test,"),
                 encoding="utf-8")
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(p, None))
    assert c.unverified
    [c2] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(FIX / "phrases-test.csv", None))
    assert not c2.unverified


def test_malay_standard_keeps_original_and_never_blocks(labels, tmp_path):
    empty = tmp_path / "e.csv"; empty.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n")
    [c] = build_labels([labels[0]], Language.MALAY, Layout.STANDARD, PhraseTable.load(empty, None))
    assert ("dose", "Ambil 1 biji 2 kali sehari selepas makan") in c.lines
    assert ("indication", "Untuk kencing manis") in c.lines
    assert "instruction_ms" not in {r for r, _ in c.lines}


def test_malay_hearing_uses_plain_wording(labels, t):
    [c] = build_labels([labels[0]], Language.MALAY, Layout.HEARING, t)
    assert ("dose", "1 biji, 2 kali sehari") in c.lines and ("instruction", "lepas makan") in c.lines


def test_tamil_hearing_shows_pictograms_and_short_text(labels, t):
    [c] = build_labels([labels[0]], Language.TAMIL, Layout.HEARING, t)
    assert ("dose", "TA 1 TA-tablet x2") in c.lines and ("instruction", "TA-after food") in c.lines
    assert c.pictograms == ["after_food"]


def test_warning_keeps_malay_alongside_translation(labels, t):
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    assert ("warning", "请放在儿童接触不到的地方 · JAUHKAN DARIPADA KANAK-KANAK") in c.lines


def test_malay_hearing_with_empty_table_falls_back_to_original_wording(labels, tmp_path):
    empty = tmp_path / "e.csv"; empty.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n")
    [c] = build_labels([labels[0]], Language.MALAY, Layout.HEARING, PhraseTable.load(empty, None))
    assert ("dose", "1 biji, 2 kali sehari") in c.lines and ("instruction", "selepas makan") in c.lines


def _table_with(tmp_path, old, new):
    p = tmp_path / "m.csv"
    p.write_text((FIX / "phrases-test.csv").read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    return PhraseTable.load(p, None)


def test_template_missing_a_placeholder_is_treated_as_unknown(labels, tmp_path):   # review #3
    t = _table_with(tmp_path, "每次{dose}{unit}，每天{tpd}次", "每次{dose}{unit}")
    with pytest.raises(UnknownPhrases) as e:
        build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    assert ("template", "dose_line", Language.CHINESE) in e.value.missing


def test_template_with_bad_braces_is_treated_as_unknown(labels, tmp_path):        # review #4
    t = _table_with(tmp_path, "每次{dose}{unit}，每天{tpd}次", "每次{剂量}{dose}{unit}{tpd}")
    with pytest.raises(UnknownPhrases):
        build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)


def test_template_problem_messages():
    from labelkita.phrases import template_problem
    assert template_problem("dose_line", "每次{dose}{unit}，每天{tpd}次") is None
    assert "{tpd}" in template_problem("dose_line", "每次{dose}{unit}")
    assert template_problem("indication", "治疗：{x}") is None
    assert template_problem("indication", "治疗：{x} {y}")
    assert template_problem("dose_line", "{dose}{unit}{tpd} {")
