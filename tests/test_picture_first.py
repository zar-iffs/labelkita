"""Picture first (Zar, 2026-12-16): on every label size, words in the selected language that the
pictures already say are left off and the pictures grow; the small Malay line keeps the MyPhIS wording."""
from dataclasses import replace

import pytest

from labelkita import usp
from labelkita.app import MASTER_PATH
from labelkita.layout import LabelSize, layout_labels
from labelkita.model import Language, Layout
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import PhraseTable
from labelkita.render import render_preview
from labelkita.translate import build_labels
from conftest import FIX
from test_usp import all_usp_gifs, make_zip


@pytest.fixture(scope="module")
def real():
    return read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")


@pytest.fixture(scope="module")
def master():
    return PhraseTable.load(MASTER_PATH, None)


def words(c):
    return {r: t for r, t in c.lines if r in ("dose", "instruction", "notes") and t}


def test_dose_grid_replaces_the_dose_words_and_sits_first_in_the_picture_column(real, master):
    [c] = build_labels([real[1]], Language.CHINESE, Layout.STANDARD, master)  # prednisolone, 6 tabs once a day
    assert c.pictograms[:2] == ["grid:6|||", "after_food"]
    assert "dose" not in words(c) and "dose_grid" not in dict(c.lines)
    assert "饭后服用" not in " ".join(t for _, t in c.lines)  # the after-food picture says it
    assert "不可突然停药" in words(c)["notes"]  # a calendar is not "do not stop suddenly"
    ms = dict(c.lines)["instruction_ms"]
    assert "Ambil 6 biji 1 Kali Sehari" in ms and "SELEPAS makan" in ms  # the pharmacist still reads it all


def test_before_or_after_food_shows_the_after_food_picture(real, master):
    [c] = build_labels([real[4]], Language.TAMIL, Layout.STANDARD, master)  # telmisartan
    assert c.pictograms == ["grid:1|||", "after_food"]
    assert words(c) == {}
    assert "SEBELUM ATAU SELEPAS makan" in dict(c.lines)["instruction_ms"]


def test_when_needed_is_only_in_the_malay_line(real, master):
    [c] = build_labels([real[2]], Language.CHINESE, Layout.STANDARD, master)  # suppository, bila perlu
    assert "as_needed" in c.pictograms
    assert "需要时使用" not in " ".join(t for _, t in c.lines)
    assert "塞入" not in words(c)["dose"]  # the rectal picture shows how
    assert "bila perlu" in dict(c.lines)["instruction_ms"]


def test_words_that_say_more_than_the_picture_stay(real, master):
    [c] = build_labels([real[3]], Language.CHINESE, Layout.STANDARD, master)  # ear drops
    assert words(c)["instruction"] == "左右两耳"  # the ear picture does not show both ears
    assert words(c)["dose"] == "每次1滴，每天3次"  # no picture shows the number of drops; no "滴入"


@pytest.mark.parametrize("how,cells", [("", "1|||"), ("sebelum tidur", "|||1"), ("pada waktu malam", "|||1"),
                                       ("petang", "||1|")])
def test_once_a_day_is_morning_unless_the_label_says_otherwise(real, master, how, cells):
    label = replace(real[4], dose_line="Ambil 1 biji 1 Kali Sehari" + (f" {how}" if how else ""))
    [c] = build_labels([label], Language.CHINESE, Layout.STANDARD, master)
    assert c.pictograms[0] == f"grid:{cells}"


def test_picture_first_can_be_turned_off(real, master):
    [c] = build_labels([real[1]], Language.CHINESE, Layout.STANDARD, master, picture_first=False)
    assert dict(c.lines)["dose"] == "每次6粒，每天1次" and dict(c.lines)["dose_grid"] == "6|||"


def test_usp_once_a_day_uses_take_in_the_morning_and_keeps_the_count_in_words(tmp_path, monkeypatch, real, master):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    [c] = build_labels([real[1]], Language.CHINESE, Layout.STANDARD, master, "usp")
    assert c.pictograms[0] == "usp:67"
    assert words(c)["dose"] == "每次6粒，每天1次"  # USP pictures show no count
    assert words(c)["instruction"] == "饭后服用"  # USP has no plain after-food picture
    bed = replace(real[1], dose_line="Ambil 6 biji 1 Kali Sehari sebelum tidur")
    [b] = build_labels([bed], Language.CHINESE, Layout.STANDARD, master, "usp")
    assert "usp:22" in b.pictograms and "usp:67" not in b.pictograms


@pytest.mark.parametrize("size", [LabelSize.STANDARD_90x60, LabelSize.FISICIEN_80x60])
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
@pytest.mark.parametrize("layout", [Layout.STANDARD, Layout.LOW_VISION])
def test_pictures_grow_but_words_never_get_smaller_than_today(qapp, real, master, lang, layout, size):
    today = layout_labels(build_labels(real, lang, layout, master, picture_first=False), size)
    new = layout_labels(build_labels(real, lang, layout, master), size)
    for t, n in zip(today, new):
        before = {x.role: x.point_size for x in t.texts}
        for x in n.texts:
            if x.role in before and x.role != "dose_grid":
                assert x.point_size >= before[x.role] - 1e-9, (x.role, x.text)
        if t.pictograms and n.pictograms and not n.pictograms[0].name.startswith("grid:"):
            assert n.pictograms[0].rect.width() >= t.pictograms[0].rect.width() - 1e-6
        assert not render_preview(n, 100).isNull()
