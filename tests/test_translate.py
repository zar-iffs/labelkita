import pytest

from labelkita.model import Language, Layout, UnknownPhrases
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import PhraseTable
from functools import partial

from labelkita.translate import build_labels as _build_labels

# These tests cover the layout without picture first, which the 8 x 6 cm FiSiCien label keeps.
# Picture first (the 9 x 6 cm default) is covered in test_picture_first.py.
build_labels = partial(_build_labels, picture_first=False)
from conftest import FIX

ALL_ROLES = {"facility", "patient", "ic_rn", "drug", "dose", "indication", "quantity_date", "warning"}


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
    assert ("dose", "服用：每次1粒，每天2次") in c.lines and ("instruction", "饭后服用") in c.lines
    assert ("quantity_date", "60 biji   02/12/2026") in c.lines  # no supply period, price or time
    assert ("instruction_ms", "Ambil 1 biji 2 Kali Sehari · Sila ambil ubat SELEPAS makan"
                          " · Untuk: Kencing manis") in c.lines
    assert ("drug", "Metformin 500mg Tab") in c.lines
    assert ("indication", "治疗：糖尿病") in c.lines
    assert ("patient", "ALI BIN CONTOH") in c.lines
    assert ("ic_rn", "00XXXXXX0001") in c.lines  # no MRN, no department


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
                                              ("indication", "Gastrik", Language.SEMAI)])


def test_missing_entry_is_unknown_not_guessed(labels, tmp_path):
    p = tmp_path / "m.csv"
    p.write_text((FIX / "phrases-test.csv").read_text(encoding="utf-8").replace("phrase,Sila ambil ubat SELEPAS makan", "phrase,zzz"),
                 encoding="utf-8")
    with pytest.raises(UnknownPhrases) as e:
        build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(p, None))
    assert e.value.missing == [("phrase", "Sila ambil ubat SELEPAS makan", Language.CHINESE)]


def test_unrecognised_instruction_must_be_in_table(t):
    from dataclasses import replace
    lab = read_phis_pdf(FIX / "sample-3-meds.pdf")[0]
    odd = replace(lab, dose_line="Sapu nipis 2 kali sehari")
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


@pytest.mark.parametrize("layout", list(Layout))
def test_malay_keeps_phis_wording_and_never_blocks(labels, tmp_path, layout):
    empty = tmp_path / "e.csv"; empty.write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n")
    out = build_labels([labels[0]], Language.MALAY, layout, PhraseTable.load(empty, None))
    lines = [x for c in out for x in c.lines]
    assert ("dose", "Ambil 1 biji 2 Kali Sehari") in lines
    assert ("instruction", "Sila ambil ubat SELEPAS makan") in lines
    assert ("indication", "Kencing manis") in lines  # the tag needs no "Untuk:"
    assert "instruction_ms" not in {r for r, _ in lines}


def test_tamil_standard_shows_pictograms_and_short_text(labels, t):
    [c] = build_labels([labels[0]], Language.TAMIL, Layout.STANDARD, t)
    assert ("dose", "TA-take: TA 1 TA-tablet x2") in c.lines and ("instruction", "TA-after food") in c.lines
    assert c.pictograms == ["after_food"]


@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_warning_is_malay_only(labels, t, lang):
    [c] = build_labels([labels[0]], lang, Layout.STANDARD, t)
    assert ("warning", "UBAT TERKAWAL JAUHI DARIPADA KANAK-KANAK") in c.lines


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_mrn_department_period_price_and_time_left_off(labels, t, layout, lang):
    text = " ".join(x for c in build_labels([labels[0]], lang, layout, t) for _, x in c.lines)
    for gone in ("KKE00000000000001", "Klinik Pesakit Luar", "[30 hari]", "01/12/26-30/12/26", "RM12.00", "09:30"):
        assert gone not in text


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


# --- the real MyPhIS labels (anonymised) ---------------------------------------------------------

from labelkita.app import master_table_path  # noqa: E402
from labelkita.translate import sentences  # noqa: E402


@pytest.fixture(scope="module")
def real():
    return read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")


@pytest.fixture(scope="module")
def master():
    return PhraseTable.load(master_table_path(), None)


def test_notes_split_into_sentences():
    assert sentences("Suntik 30 minit SEBELUM makan. Simpan dalam petisejuk (2-8 C). Jangan Dibekukan.") == [
        "Suntik 30 minit SEBELUM makan", "Simpan dalam petisejuk (2-8 C)", "Jangan Dibekukan"]
    assert sentences("Basuh tangan sebelum dan selepas guna.. Jangan guna lebih dari 7 hari.") == [
        "Basuh tangan sebelum dan selepas guna", "Jangan guna lebih dari 7 hari"]
    assert sentences("") == []


@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
@pytest.mark.parametrize("layout", list(Layout))
def test_real_labels_translate_with_shipped_phrase_list(real, master, lang, layout):
    out = build_labels(real, lang, layout, master)
    assert len(out) == (10 if layout is Layout.LOW_VISION else 5)


def test_real_insulin_label_in_chinese(real, master):
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, master)
    assert ("dose", "注射：每次1单位，每天2次") in c.lines
    # under the skin / 30 min before food / fridge: pictograms, no words; our set has no
    # "don't freeze" pictogram, so that one is in words
    assert "instruction" not in {r for r, _ in c.lines}
    assert ("notes", "不可冷冻") in c.lines
    assert c.pictograms == ["inject_under_skin", "before_food_30min", "refrigerate"]
    assert c.captions == {"before_food_30min": "30分钟", "refrigerate": "2-8°C"}
    ms = dict(c.lines)["instruction_ms"]  # the Malay original keeps everything for checking
    for part in ("Suntik 1 unit 2 kali sehari", "Dibawah Kulit", "Suntik 30 minit SEBELUM makan",
                 "Simpan dalam petisejuk (2-8 C)", "Jangan Dibekukan."):
        assert part in ms


def test_real_insulin_label_in_malay_keeps_all_wording(real, master):
    [c] = build_labels([real[0]], Language.MALAY, Layout.STANDARD, master)
    assert ("instruction", "Dibawah Kulit") in c.lines
    assert ("notes", "Suntik 30 minit SEBELUM makan. Simpan dalam petisejuk (2-8 C). Jangan Dibekukan.") in c.lines
    assert c.captions == {"before_food_30min": "30 minit", "refrigerate": "2-8°C"}


def test_real_label_without_indication_has_no_indication_line(real, master):
    [c] = build_labels([real[1]], Language.CHINESE, Layout.STANDARD, master)
    assert "indication" not in {r for r, _ in c.lines}
    assert ("dose", "每次6粒，每天1次") in c.lines  # no "take:" (omit_verb Ambil)


def test_real_as_needed_suppository_is_not_told_to_swallow(real, master):
    [c] = build_labels([real[2]], Language.CHINESE, Layout.STANDARD, master)
    assert dict(c.lines)["dose"] == "塞入：每次1粒栓剂，每天2次"
    assert "服用" not in dict(c.lines)["instruction"]
    assert "as_needed" in c.pictograms


def test_real_low_vision_second_label_is_only_how_to_take(real, master):
    a, b = build_labels([real[0]], Language.TAMIL, Layout.LOW_VISION, master)
    assert {r for r, _ in b.lines} == {"patient", "drug", "indication", "dose", "notes"}  # small repeat of what it's for
    assert ("notes", "உறைய வைக்க வேண்டாம்") in b.lines  # don't freeze: no pictogram of ours
    assert b.captions == {"before_food_30min": "30 நிமிடம்", "refrigerate": "2-8°C"}
    assert {"instruction_ms", "quantity_date", "warning", "indication"} <= {r for r, _ in a.lines}


def test_dose_grid_default_rule_and_named_times():
    from labelkita.dose_grid import dose_grid
    assert dose_grid("1", "biji", "1", []) == "1|||"
    assert dose_grid("2", "biji", "2", []) == "2|||2"
    assert dose_grid("1", "kapsul", "3", []) == "1|1||1"
    assert dose_grid("1", "biji", "4", []) == "1|1|1|1"
    assert dose_grid("1", "biji", "1", ["night"]) == "|||1"           # MyPhIS named the time
    assert dose_grid("1", "biji", "2", ["night"]) == ""               # names don't match: no guess
    assert dose_grid("1", "biji", "2", ["as_needed"]) == ""
    assert dose_grid("1", "supp", "2", []) == ""                      # tablets and capsules only
    assert dose_grid("1", "biji", "5", []) == ""
    assert dose_grid("1", "biji", None, []) == ""


@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_real_labels_get_dose_grid_only_for_tablets(real, master, lang):
    grids = [dict(c.lines).get("dose_grid", "") for c in build_labels(real, lang, Layout.STANDARD, master)]
    assert grids == ["", "6|||", "", "", "1|||"]


def test_immediately_before_food_phrase(tmp_path):
    from labelkita.phrases import MASTER_PATH
    t = PhraseTable.load(MASTER_PATH, None)
    for key in ("serta merta sebelum makan", "Sila ambil ubat SERTA MERTA SEBELUM makan"):
        assert t.lookup("phrase", key).pictograms == ["immediately_before_food"]


# --- indication tag (2026-12-16) ---

def test_indication_sits_right_under_drug(labels, t):
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    roles = [r for r, _ in c.lines]
    assert roles.index("indication") == roles.index("drug") + 1


def test_low_vision_second_label_repeats_indication(labels, t):
    first, second = build_labels([labels[0]], Language.CHINESE, Layout.LOW_VISION, t)
    assert [r for r, _ in second.lines][:3] == ["patient", "drug", "indication"]
    assert ("indication", "治疗：糖尿病") in second.lines and ("indication", "治疗：糖尿病") in first.lines


def test_malay_check_line_carries_indication(labels, t):
    [c] = build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, t)
    assert dict(c.lines)["instruction_ms"].endswith(" · Untuk: Kencing manis")


def _without_indication(tmp_path, key="kencing manis"):
    p = tmp_path / "no-ind.csv"
    rows = (FIX / "phrases-test.csv").read_text(encoding="utf-8").splitlines(keepends=True)
    p.write_text("".join(r for r in rows if not r.startswith(f"indication,{key},")), encoding="utf-8")
    return PhraseTable.load(p, None)


@pytest.mark.parametrize("layout", list(Layout))
def test_malay_for_now_prints_malay_and_marks_unverified(labels, tmp_path, layout):
    table = _without_indication(tmp_path)
    out = build_labels([labels[0]], Language.CHINESE, layout, table,
                       malay_indications=frozenset({"kencing manis"}))
    assert ("indication", "Kencing manis") in out[0].lines
    assert all(c.unverified for c in out)
    with pytest.raises(UnknownPhrases) as e:
        build_labels([labels[0]], Language.CHINESE, layout, table)
    assert e.value.missing == [("indication", "Kencing manis", Language.CHINESE)]


def test_malay_for_now_does_not_hide_other_missing_phrases(labels, tmp_path):
    p = tmp_path / "m.csv"
    p.write_text((FIX / "phrases-test.csv").read_text(encoding="utf-8")
                 .replace("phrase,Sila ambil ubat SELEPAS makan", "phrase,zzz")
                 .replace("indication,kencing manis,", "indication,zzz2,"), encoding="utf-8")
    with pytest.raises(UnknownPhrases) as e:
        build_labels([labels[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(p, None),
                     malay_indications=frozenset({"kencing manis"}))
    assert e.value.missing == [("phrase", "Sila ambil ubat SELEPAS makan", Language.CHINESE)]


# --- declutter (2026-12-16): leave off low-value and repeated wording ---

@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
@pytest.mark.parametrize("layout", list(Layout))
def test_generic_follow_directions_note_is_left_off(real, master, lang, layout):
    out = build_labels([real[1]], lang, layout, master)
    words = " ".join(x for c in out for _, x in c.lines)
    assert "arahan doktor" not in words and "医生或药剂师" not in words and "மருத்துவர் அல்லது" not in words
    assert "Jangan berhenti ambil ubat dengan tiba-tiba" in words or "不可突然停药" in words \
        or "திடீரென மருந்தை நிறுத்த வேண்டாம்" in words  # the safety note stays


def test_ear_drops_say_where_once(real, master):
    [c] = build_labels([real[3]], Language.CHINESE, Layout.STANDARD, master)
    assert dict(c.lines)["instruction"] == "左右两耳"
    assert "Dititis" not in dict(c.lines)["instruction_ms"] and "Dalam Telinga Kanan dan Kiri" in dict(c.lines)["instruction_ms"]
    assert c.pictograms == ["ear_drops"]
    [m] = build_labels([real[3]], Language.MALAY, Layout.STANDARD, master)
    assert dict(m.lines)["instruction"] == "Dalam Telinga Kanan dan Kiri"


def test_suppository_still_says_rectal_in_words(real, master):
    """The route prints no words in Chinese/Tamil ("-"), so the how-to-use wording is not a repeat."""
    for lang, words in ((Language.CHINESE, "塞入肛门内"), (Language.TAMIL, "ஆசனவாயினுள் செலுத்தவும்")):
        [c] = build_labels([real[2]], lang, Layout.STANDARD, master)
        assert words in dict(c.lines)["instruction"]


def test_take_is_left_off_but_other_verbs_stay(real, master):
    lines = lambda i, lang=Language.CHINESE: dict(build_labels([real[i]], lang, Layout.STANDARD, master)[0].lines)  # noqa: E731
    assert lines(1)["dose"] == "每次6粒，每天1次"
    assert lines(0)["dose"].startswith("注射：") and lines(2)["dose"].startswith("塞入：") and lines(3)["dose"].startswith("滴入：")
    assert lines(1)["instruction_ms"].startswith("Ambil 6 biji 1 Kali Sehari")  # check line: exactly as MyPhIS
    assert lines(1, Language.MALAY)["dose"] == "6 biji 1 Kali Sehari"
    assert lines(0, Language.MALAY)["dose"] == "Suntik 1 unit 2 kali sehari"


def test_older_apps_downloading_this_phrase_list_keep_the_take_verb(master):
    """Older versions don't know omit_verb: the verb entry itself must still be translated."""
    e = master.lookup("verb", "Ambil")
    assert e.zh and e.zh != "-" and e.ta and e.ta != "-" and e.plain_ms == "Ambil"


def test_indication_tag_has_no_prefix(real, master):
    for lang, words in ((Language.CHINESE, "糖尿病"), (Language.TAMIL, "நீரிழிவு நோய்")):
        [c] = build_labels([real[0]], lang, Layout.STANDARD, master)
        assert ("indication", words) in c.lines


def test_check_line_keeps_every_safety_sentence(real, master):
    ms = lambda i: dict(build_labels([real[i]], Language.TAMIL, Layout.STANDARD, master)[0].lines)["instruction_ms"]  # noqa: E731
    assert "Simpan dalam petisejuk (2-8 C). Jangan Dibekukan." in ms(0)
    assert "Jangan guna lebih dari 7 hari." in ms(2) and ".." not in ms(2)
    assert "Lupuskan ubat 1 bulan selepas dibuka. Tarikh Luput:" in ms(3)
