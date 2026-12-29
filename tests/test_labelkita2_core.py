from pathlib import Path

import pytest

from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import MASTER_PATH, PhraseTable
import labelkita2
from labelkita2 import paths
from labelkita2.labels import build_medicines
from labelkita2.settings import Settings

from labelkita2_helpers import install_stand_ins

FIX = Path(__file__).parent / "fixtures" / "phis-real-anon-5-meds.pdf"


def test_version_is_the_2_line():
    assert labelkita2.__version__.startswith("2.")


def test_home_honours_labelkita_home(tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "x"))
    assert paths.home() == tmp_path / "x"


def test_home_default_is_its_own_folder(monkeypatch):
    monkeypatch.delenv("LABELKITA_HOME", raising=False)
    assert paths.home().name.lower() in ("labelkita2", ".labelkita2")


def test_settings_defaults_and_round_trip(tmp_path):
    s = Settings(tmp_path / "settings.json")
    assert (s.skin, s.tag_style, s.printer) == ("glass", "outline", "")
    s.skin, s.tag_style, s.printer = "dark", "black", "Godex"
    s.save()
    t = Settings(tmp_path / "settings.json")
    assert (t.skin, t.tag_style, t.printer) == ("dark", "black", "Godex")


def test_bad_settings_file_gives_defaults(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text("{not json")
    assert Settings(p).skin == "glass"
    p.write_text('{"skin": "pink", "indication_tag": 3}')
    s = Settings(p)
    assert (s.skin, s.tag_style) == ("glass", "outline")


def test_build_medicines_on_the_real_layout(tmp_path, monkeypatch, qapp):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    install_stand_ins()
    meds = build_medicines(read_phis_pdf(FIX), PhraseTable.load(MASTER_PATH, None))
    assert [m.number for m in meds] == [1, 2, 3, 4, 5]
    assert all(len(m.labels) == 2 for m in meds)
    assert meds[1].drug.startswith("Prednisolone") and meds[1].no_picture
    assert meds[3].no_picture == ()


def test_2_0_has_its_own_icon():
    root = Path(__file__).resolve().parents[1]
    from labelkita2.gui.logo import LOGO_SVG
    from labelkita.gui.logo import LOGO_SVG as OLD
    assert LOGO_SVG.exists() and LOGO_SVG.read_bytes() != OLD.read_bytes()
    assert (root / "build" / "icon2.ico").exists()
    assert 'icon2.ico' in (root / "build" / "labelkita2.spec").read_text()
