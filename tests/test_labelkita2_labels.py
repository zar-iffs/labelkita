"""LabelKita 2.0 labels (Malay, low vision, USP only): morning rule, picture-led sizing and the
list of MyPhIS wordings USP has no picture for. The 0.1.x defaults must not change."""
from pathlib import Path

import pytest

from labelkita import usp
from labelkita.layout import LabelSize, layout_labels
from labelkita.model import Language, Layout
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import MASTER_PATH, PhraseTable
from labelkita.translate import build_labels

from labelkita2_helpers import install_stand_ins

FIX = Path(__file__).parent / "fixtures" / "phis-real-anon-5-meds.pdf"


@pytest.fixture
def usp_home(tmp_path, monkeypatch, qapp):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    install_stand_ins()


def _build(**kw):
    table = PhraseTable.load(MASTER_PATH, None)
    return build_labels(read_phis_pdf(FIX), Language.MALAY, Layout.LOW_VISION, table, "usp", **kw)


def _second(contents, med):  # label 2 of medicine `med` (1-based)
    return contents[2 * med - 1]


def test_once_a_day_gets_morning_picture(usp_home):
    morning = usp.usp_name("morning")
    on = _build(morning_rule=True)
    off = _build()
    for med in (2, 5):  # Prednisolone, Telmisartan: "1 Kali Sehari"
        assert morning in _second(on, med).pictograms
        assert morning not in _second(off, med).pictograms


def test_malay_words_kept(usp_home):
    on = _build(morning_rule=True, picture_led=True)
    off = _build()
    assert [c.lines for c in on] == [c.lines for c in off]


def test_no_picture_list(usp_home):
    c = _build(morning_rule=True, picture_led=True)
    assert "Sila ambil ubat SELEPAS makan" in _second(c, 2).no_picture
    assert "Boleh diambil SEBELUM ATAU SELEPAS makan" in _second(c, 5).no_picture
    assert _second(c, 4).no_picture == ()
    assert all(c[i].no_picture == () for i in range(0, 10, 2))


def test_picture_led_pictures_bigger(usp_home):
    led = layout_labels(_build(morning_rule=True, picture_led=True), LabelSize.STANDARD_90x60)
    plain = layout_labels([c for c in _build(morning_rule=True)], LabelSize.STANDARD_90x60)
    assert _second(led, 2).pictograms[0].rect.width() >= 24 - 1e-6
    assert _second(plain, 2).pictograms[0].rect.width() < 20


def test_picture_led_fits_on_both_sizes(usp_home):
    for size in LabelSize:
        assert len(layout_labels(_build(morning_rule=True, picture_led=True), size)) == 10


def test_defaults_unchanged(usp_home):
    for c in _build():
        assert c.picture_led is False and c.no_picture == ()


# ---- Chinese dose line (design B) and no indication repeat on label 2

from labelkita.layout import LabelSize as _LS
from labelkita2.chinese_dose import chinese_dose
from labelkita2.labels import build_medicines


@pytest.mark.parametrize("line,want", [
    ("Ambil 6 biji 1 Kali Sehari", "每次 6 粒\n每天 1 次"),
    ("Titis 1 titis 3 kali sehari", "每次 1 滴\n每天 3 次"),
    ("Masukkan 1 supp 2 kali sehari, bila perlu", "每次 1 粒\n每天 2 次\n需要时使用"),
    ("Suntik 1 unit 2 kali sehari", "每次 1 单位\n每天 2 次"),
    ("Ambil 1 kapsul 1 Kali Sehari", "每次 1 粒\n每天 1 次"),
    ("Ambil 1/2 biji 2 kali sehari", "每次 1/2 粒\n每天 2 次"),
    ("Ambil 1 1/2 biji 2 kali sehari", "每次 1 1/2 粒\n每天 2 次"),
    ("Sedut 2 puff", "每次 2 喷"),
])
def test_chinese_dose_set(line, want):
    assert chinese_dose(line) == want


@pytest.mark.parametrize("line", [
    "Ambil 1 sudu 3 kali sehari", "Ambil 1 biji setiap 8 jam", "Ambil 1 biji 2 kali sehari, 1 jam sebelum makan",
    "Ikut arahan doktor", ""])
def test_chinese_dose_outside_set_stays_malay(line):
    assert chinese_dose(line) is None


def _meds(**kw):
    table = PhraseTable.load(MASTER_PATH, None)
    return build_medicines(read_phis_pdf(FIX), table, _LS.STANDARD_90x60, **kw)


def test_label_2_has_no_indication_label_1_keeps_it(usp_home):
    for m in _meds():
        first, second = m.labels
        assert not any(t.role == "indication" for t in second.texts)
    assert any(t.role == "indication" for t in _meds()[0].labels[0].texts)


def test_chinese_dose_on_label_2_only(usp_home):
    base, zh = _meds(), _meds(chinese_dose_line=True)
    assert not any(m.dose_not_chinese for m in zh)
    for b, z in zip(base, zh):
        assert [t.text for t in b.labels[0].texts] == [t.text for t in z.labels[0].texts]
    second = {t.role: " ".join(t.text.split()) for t in zh[1].labels[1].texts}  # layout may add breaks / nbsp
    assert second["dose"] == "每次 6 粒 每天 1 次"
    assert "6 biji 1 Kali Sehari" in second["instruction_ms"]
