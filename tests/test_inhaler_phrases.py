"""MyPhIS wording Zar checked on 2026-12-17: an inhaler label (sedut = puff, kumur mulut = rinse
the mouth after use, masalah paru-paru = asthma/COPD/COAD), "habiskan" (same picture as "do not
stop"), and the too-general "see a doctor if allergic", left off in every language."""
from dataclasses import replace

import pytest

from labelkita.app import MASTER_PATH
from labelkita.model import Language, Layout
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import PhraseTable
from labelkita.translate import build_labels
from conftest import FIX

ALLERGY = "Jumpa doktor sekiranya ada berlaku alahan"
FINISH = "Makan pada masa ditetapkan dan habiskan makan ubat ini"


@pytest.fixture(scope="module")
def real():
    return read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")


@pytest.fixture(scope="module")
def master():
    return PhraseTable.load(MASTER_PATH, None)


def inhaler(real):
    return replace(real[0], dose_line="Sedut 2 puff 2 kali sehari", route="", how_to_use="Disedut",
                   notes=f"Kumur mulut selepas menggunakan alat ini. {ALLERGY}", indication="Masalah Paru-paru")


def text(c):
    return " ".join(t for _, t in c.lines)


@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
@pytest.mark.parametrize("layout", [Layout.STANDARD, Layout.LOW_VISION])
def test_inhaler_label_has_every_phrase(real, master, lang, layout):
    out = build_labels([inhaler(real)], lang, layout, master)  # no unknown phrases
    assert "inhaler" in [p for c in out for p in c.pictograms]
    assert all("Jumpa doktor" not in text(c) for c in out)  # left off, Malay check line too


def test_inhaler_words(real, master):
    [c] = build_labels([inhaler(real)], Language.CHINESE, Layout.STANDARD, master)
    t = text(c)
    assert "使用后请漱口" in t and "肺部疾病" in t
    assert "Kumur mulut selepas menggunakan alat ini" in dict(c.lines)["instruction_ms"]


def test_rinse_after_use_is_not_the_usp_gargle_picture(real, master):
    from labelkita import usp
    assert "gargle" not in usp.keyword_names("Kumur mulut selepas menggunakan alat ini")


@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
def test_finish_the_medicine_shows_the_do_not_stop_picture_without_words(real, master, lang):
    label = replace(real[1], how_to_use=FINISH, notes="")
    [c] = build_labels([label], lang, Layout.STANDARD, master)
    assert "keep_taking_daily" in c.pictograms
    words = master.lookup("phrase", FINISH).text_for(lang)
    assert words not in text(c)  # the picture says it; the Malay check line keeps the wording
    assert "habiskan" in dict(c.lines)["instruction_ms"]
