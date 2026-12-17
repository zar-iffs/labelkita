"""The optional USP pictogram set: imported by each user, never shipped, never mixed with ours."""
import base64
import zipfile

import pytest

from labelkita import usp
from labelkita.model import Language, Layout
from labelkita.phis_reader import read_phis_pdf
from labelkita.app import MASTER_PATH
from labelkita.phrases import PhraseTable
from functools import partial

from labelkita.translate import build_labels as _build_labels

# These tests cover the layout without picture first (the parts picture first builds on).
# Picture first, the app's default, is covered in test_picture_first.py.
build_labels = partial(_build_labels, picture_first=False)
from conftest import FIX

# a valid 1x1 GIF (stands in for the USP images, which are not in this repository)
GIF = base64.b64decode("R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


def make_zip(path, names, data=GIF):
    with zipfile.ZipFile(path, "w") as z:
        for n in names:
            z.writestr(n, data)
        z.writestr("pictogif/README.TXT", "readme")
        z.writestr("pictogif/INDEX.PDF", "%PDF")
    return path


def all_usp_gifs():
    return [f"pictogif/{n}.GIF" for n in usp.USP_MAP.values()]


def test_import_copies_only_the_gif_pictograms_unchanged(home, tmp_path):
    z = make_zip(tmp_path / "pictogif.zip", all_usp_gifs() + ["pictogif/05a.gif", "../12.GIF", "x/notes.GIF"])
    assert not usp.installed()
    n = usp.import_zip(z)
    assert usp.installed()
    assert n == len(set(usp.USP_MAP.values())) + 2  # 05A, and 12 lands in the USP folder by its name only
    assert (usp.usp_dir() / "18.GIF").read_bytes() == GIF
    assert (usp.usp_dir() / "05A.GIF").exists()
    assert (usp.usp_dir() / "12.GIF").exists() and not (home.parent / "12.GIF").exists()
    assert sorted(p.name for p in usp.usp_dir().iterdir() if not p.name.endswith(".GIF")) == []


def test_import_rejects_files_that_are_not_the_usp_gif_zip(home, tmp_path):
    bad = tmp_path / "bad.zip"
    bad.write_bytes(b"not a zip")
    with pytest.raises(usp.ImportFailed, match="not a zip"):
        usp.import_zip(bad)
    eps = make_zip(tmp_path / "pictoeps.zip", ["pictoeps/18.EPS"])
    with pytest.raises(usp.ImportFailed, match="GIF zip"):
        usp.import_zip(eps)
    assert not usp.installed()


def test_import_skips_files_that_are_not_gifs(home, tmp_path):
    z = make_zip(tmp_path / "p.zip", all_usp_gifs())
    with zipfile.ZipFile(z, "a") as f:
        f.writestr("pictogif/99.GIF", b"MZ not a picture")
    usp.import_zip(z)
    assert usp.image_path("99") is None


def test_usp_names_only_for_mapped_and_imported(home, tmp_path):
    assert usp.usp_name("with_food") is None  # not imported yet
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    assert usp.usp_name("with_food") == "usp:18"
    assert usp.usp_name("after_food") is None  # USP only has "1 hour / 2 hours after meals"


@pytest.fixture
def real():
    return read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")


def test_usp_mode_swaps_pictograms_and_never_mixes(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    master = PhraseTable.load(MASTER_PATH, None)
    [ours] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, master)
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, master, "usp")
    assert ours.pictograms == ["inject_under_skin", "before_food_30min", "refrigerate"]
    assert c.pictograms == ["usp:61", "usp:20"]  # no USP "before food": left off, not filled with ours
    assert c.captions == {"usp:20": "2-8°C"}
    # the 30-minutes-before-food instruction lost its pictogram, so it is printed in Chinese words
    assert "饭前30分钟注射" in dict(c.lines)["notes"]
    [ta] = build_labels([real[0]], Language.TAMIL, Layout.STANDARD, master, "usp")
    assert "உணவுக்கு 30 நிமிடம் முன் ஊசி போடவும்" in dict(ta.lines)["notes"]
    assert c.unverified  # draft wording: the banner asks staff to check it
    assert all(p.startswith("usp:") for p in c.pictograms)


def test_usp_mode_without_import_gives_words_only(home, real):
    master = PhraseTable.load(MASTER_PATH, None)
    for label in real:
        for c in build_labels([label], Language.TAMIL, Layout.STANDARD, master, "usp"):
            assert c.pictograms == []


def test_usp_picture_is_drawn_from_this_computer_only(home, tmp_path):
    from labelkita.render import pictogram_path
    assert pictogram_path("usp:18") is None
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    assert pictogram_path("usp:18") == usp.usp_dir() / "18.GIF"


def test_usp_labels_render(home, tmp_path, real, qtbot):
    from labelkita.layout import LabelSize, layout_label
    from labelkita.render import render_pdf_bytes, render_preview
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    master = PhraseTable.load(MASTER_PATH, None)
    contents = build_labels(real, Language.CHINESE, Layout.STANDARD, master, "usp")
    placed = [layout_label(c, LabelSize.STANDARD_90x60) for c in contents]
    assert render_pdf_bytes(placed, LabelSize.STANDARD_90x60).startswith(b"%PDF")
    assert not render_preview(placed[0], 100).isNull()


def test_no_usp_images_in_the_app_package():
    from pathlib import Path
    import labelkita
    root = Path(labelkita.__file__).parent
    assert not [p for p in root.rglob("*") if p.suffix.lower() in (".gif", ".eps")]


def _window(qtbot, tmp_path):
    import shutil
    from labelkita.gui.main_window import MainWindow
    shutil.copy(FIX / "phrases-test.csv", tmp_path / "master.csv")
    table = PhraseTable.load(tmp_path / "master.csv", tmp_path / "local.csv")
    w = MainWindow(table, tmp_path / "settings.json")
    qtbot.addWidget(w)
    return w


def test_choosing_usp_asks_for_the_licence_then_the_zip(home, tmp_path, qtbot, monkeypatch):
    import json
    from labelkita.gui.main_window import MainWindow
    w = _window(qtbot, tmp_path)
    assert w.pictogram_set == "ours" and w.usp_button.text() == "Import USP set…"
    # pharmacist cancels the licence notice: stays on our set
    monkeypatch.setattr(MainWindow, "_accept_usp_notice", lambda self: False)
    w.picto_box._group.button(1).click()
    assert w.pictogram_set == "ours" and w.picto_box.currentData() == "ours"
    # accepts and picks the zip: USP set is used and remembered
    z = make_zip(tmp_path / "pictogif.zip", all_usp_gifs())
    monkeypatch.setattr(MainWindow, "_accept_usp_notice", lambda self: True)
    monkeypatch.setattr(MainWindow, "_choose_usp_zip", lambda self: str(z))
    w.picto_box._group.button(1).click()
    assert w.pictogram_set == "usp" and w.usp_button.text() == "Re-import USP set"
    assert json.loads((tmp_path / "settings.json").read_text())["pictogram_set"] == "usp"
    w.open_pdf(FIX / "sample-3-meds.pdf")
    w.set_choice(Language.CHINESE, Layout.STANDARD)
    assert w.preview_count() == 3
    assert all(p.name.startswith("usp:") for pl in w._placed for p in pl.pictograms)


def test_saved_usp_choice_falls_back_when_the_set_is_gone(home, tmp_path, qtbot):
    import json
    (tmp_path / "settings.json").write_text(json.dumps({"pictogram_set": "usp"}))
    w = _window(qtbot, tmp_path)
    assert w.pictogram_set == "ours"


def test_usp_words_fall_back_to_plain_malay_when_missing(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    lines = MASTER_PATH.read_text(encoding="utf-8").splitlines()
    table_path = tmp_path / "no-usp-words.csv"
    table_path.write_text("\n".join(l for l in lines if not l.startswith("usp_words,")) + "\n", encoding="utf-8")
    t = PhraseTable.load(table_path, None)
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, t, "usp")
    assert "suntik 30 minit sebelum makan" in dict(c.lines)["notes"]


def test_our_set_still_prints_no_words_for_injection_timing(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(MASTER_PATH, None))
    assert dict(c.lines)["notes"] == "不可冷冻"  # only "don't freeze" (no pictogram of ours), not the timing


def test_usp_labels_have_no_dose_grid(home, tmp_path):
    from labelkita.dose_grid import ROLE
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    labels = read_phis_pdf(FIX / "sample-3-meds.pdf")
    t = PhraseTable.load(FIX / "phrases-test.csv", None)
    ours = build_labels(labels, Language.CHINESE, Layout.STANDARD, t)
    assert any(r == ROLE for c in ours for r, _ in c.lines)  # our set shows the grid
    for c in build_labels(labels, Language.CHINESE, Layout.STANDARD, t, "usp"):
        assert ROLE not in {r for r, _ in c.lines}
        assert all(p.startswith("usp:") for p in c.pictograms)


def test_usp_pictogram_is_as_wide_as_ours_and_keeps_its_shape(home, tmp_path, real, qtbot):
    """Uniform size: a USP picture is drawn as wide as one of ours would be, its height following
    the GIF's own shape (caption and copyright mark included, never cropped or stretched)."""
    import struct
    from labelkita.layout import LabelSize, layout_label
    data = GIF[:6] + struct.pack("<HH", 170, 220) + GIF[10:]  # a GIF the shape of a USP pictogram
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs(), data))
    master = PhraseTable.load(MASTER_PATH, None)
    insulin = real[0]
    ours = layout_label(build_labels([insulin], Language.CHINESE, Layout.STANDARD, master)[0], LabelSize.STANDARD_90x60)
    theirs = layout_label(build_labels([insulin], Language.CHINESE, Layout.STANDARD, master, "usp")[0],
                          LabelSize.STANDARD_90x60)
    assert theirs.pictograms
    for p in theirs.pictograms:
        assert abs(p.rect.height() / p.rect.width() - 220 / 170) < 0.01
        assert p.rect.width() >= min(q.rect.width() for q in ours.pictograms) - 1e-6


def test_zooming_usp_labels_draws_the_gif_unchanged(home, tmp_path, qtbot):
    """Zoom only redraws the preview bigger; the USP image itself is never edited or saved."""
    from labelkita.model import Language, Layout
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    before = {p.name: p.read_bytes() for p in usp.usp_dir().iterdir()}
    w = _window(qtbot, tmp_path)
    w.pictogram_set = "usp"
    w.open_pdf(FIX / "sample-3-meds.pdf")
    w.set_choice(Language.CHINESE, Layout.STANDARD)
    assert w.preview_count() == 3
    for z in (50, 400, None):
        w.set_zoom(z)
        assert not w._cards[0].preview_label.pixmap().isNull()
    assert {p.name: p.read_bytes() for p in usp.usp_dir().iterdir()} == before


def test_usp_notice_gives_the_real_steps(home, tmp_path, qtbot):
    """USP has no direct download: the user fills in a form and USP emails the links."""
    win = _window(qtbot, tmp_path)
    text = win.usp_notice_box().text()
    assert usp.LICENCE_URL in text
    for step in ("Fill in the form", "emails you the download links", "GIF zip", "Come back here"):
        assert step in text


def _pred(real, dose_line, how_to_use=""):
    from dataclasses import replace
    return replace(real[1], dose_line=dose_line, how_to_use=how_to_use, notes="")


def _all_with_schedules():
    return all_usp_gifs() + [f"pictogif/{n}.GIF" for n in (*usp.SCHEDULE.values(), *usp.SCHEDULE_WITH_MEALS.values())]


@pytest.mark.parametrize("tpd, number", [("2", "04"), ("3", "16"), ("4", "15")])
def test_usp_shows_times_a_day_where_our_dose_grid_would(home, tmp_path, real, tpd, number):
    """USP's "Take n times a day" stands in for our dose grid (which is never on a USP label)."""
    usp.import_zip(make_zip(tmp_path / "p.zip", _all_with_schedules()))
    master = PhraseTable.load(MASTER_PATH, None)
    [c] = build_labels([_pred(real, f"Ambil 1 biji {tpd} kali sehari", "Sila ambil ubat SELEPAS makan")],
                       Language.CHINESE, Layout.STANDARD, master, "usp")
    assert c.pictograms == [f"usp:{number}"]
    assert "饭后服用" in dict(c.lines)["instruction"]  # USP has no plain "after meals": words stay


@pytest.mark.parametrize("tpd, number", [("2", "03"), ("3", "14"), ("4", "13")])
def test_usp_times_a_day_with_meals_replaces_take_with_meals(home, tmp_path, real, tpd, number):
    usp.import_zip(make_zip(tmp_path / "p.zip", _all_with_schedules()))
    master = PhraseTable.load(MASTER_PATH, None)
    [c] = build_labels([_pred(real, f"Ambil 1 biji {tpd} kali sehari", "bersama makanan")],
                       Language.CHINESE, Layout.STANDARD, master, "usp")
    assert c.pictograms == [f"usp:{number}"]


def test_usp_times_a_day_never_for_once_a_day_as_needed_or_non_tablets(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", _all_with_schedules()))
    master = PhraseTable.load(MASTER_PATH, None)
    for label in (_pred(real, "Ambil 1 biji 1 Kali Sehari"),          # USP has no "once a day"
                  _pred(real, "Ambil 1 biji 2 kali sehari, bila perlu"),
                  real[3]):                                           # ear drops 3 times a day
        [c] = build_labels([label], Language.CHINESE, Layout.STANDARD, master, "usp")
        assert not set(c.pictograms) & {f"usp:{n}" for n in (*usp.SCHEDULE.values(), *usp.SCHEDULE_WITH_MEALS.values())}


def test_usp_times_a_day_needs_its_gif(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))  # older import without 04
    [c] = build_labels([_pred(real, "Ambil 1 biji 2 kali sehari", "bersama makanan")],
                       Language.CHINESE, Layout.STANDARD, PhraseTable.load(MASTER_PATH, None), "usp")
    assert c.pictograms == ["usp:18"]


def test_do_not_freeze_shows_usp_51_in_usp_mode_and_words_in_both(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs() + ["pictogif/51.GIF"]))
    master = PhraseTable.load(MASTER_PATH, None)
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, master, "usp")
    assert c.pictograms == ["usp:61", "usp:20", "usp:51"]
    assert "不可冷冻" in dict(c.lines)["notes"]
    [ours] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, master)
    assert ours.pictograms == ["inject_under_skin", "before_food_30min", "refrigerate"]  # no USP in our set
    assert "不可冷冻" in dict(ours.lines)["notes"]
    [ta] = build_labels([real[0]], Language.TAMIL, Layout.STANDARD, master, "usp")
    assert "உறைய வைக்க வேண்டாம்" in dict(ta.lines)["notes"]


def test_usp_only_names_are_never_drawn_with_our_set(home, tmp_path, real):
    """Even if a phrase names a USP-only pictogram in its own Pictograms column."""
    lines = MASTER_PATH.read_text(encoding="utf-8").splitlines()
    lines = [l.replace("phrase,Jangan Dibekukan,-,-,,jangan bekukan,,", "phrase,Jangan Dibekukan,-,-,,jangan bekukan,do_not_freeze,")
             .replace("phrase,Jangan Dibekukan,不可冷冻,உறைய வைக்க வேண்டாம்,,jangan bekukan,,", "phrase,Jangan Dibekukan,-,-,,jangan bekukan,do_not_freeze,")
             for l in lines]
    p = tmp_path / "t.csv"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    [c] = build_labels([real[0]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(p, None))
    assert "do_not_freeze" not in c.pictograms
    assert "jangan bekukan" in dict(c.lines)["notes"]  # "-" but nothing to show it: words instead


def test_usp_only_names_do_not_clash_with_ours():
    assert not set(usp.USP_ONLY) & set(usp.USP_MAP)
    assert set(usp.USP_ONLY.values()) & set(usp.USP_MAP.values()) == {"41"}  # wash hands (before and after)


def _every_gif():
    nums = {*usp.USP_MAP.values(), *usp.USP_ONLY.values(), *usp.SCHEDULE.values(),
            *usp.SCHEDULE_WITH_MEALS.values(), *usp.COMBINED.values()}
    return [f"pictogif/{n}.GIF" for n in nums]


def _with(real, i, **kw):
    from dataclasses import replace
    return replace(real[i], **kw)


@pytest.mark.parametrize("text, name", [
    ("Jangan kunyah", "do_not_chew"), ("Kunyah sebelum telan", "chew"), ("Jangan goncang", "do_not_shake"),
    ("Goncang botol sebelum guna", "shake_well"), ("Kumur dan jangan telan", "gargle"),
    ("Ambil sejam sebelum makan", "before_food_1h"), ("Ambil 1 jam sebelum makan", "before_food_1h"),
    ("Boleh menyebabkan mengantuk", "drowsy"), ("Jangan memandu jika mengantuk", "no_driving_if_drowsy"),
    ("Elakkan alkohol/ arak/ minuman keras", "no_alcohol"), ("Basuh tangan sebelum dan selepas guna", "wash_hands_before_after")])
def test_myphis_wording_calls_for_usp_pictograms(text, name):
    assert name in usp.keyword_names(text)


@pytest.mark.parametrize("text, never", [
    ("Jangan kunyah", "chew"), ("Jangan goncang", "shake_well"), ("Jangan memandu jika mengantuk", "drowsy"),
    ("Sila ambil ubat SELEPAS makan", "after_food_1h"), ("Suntik 30 minit SEBELUM makan", "before_food_1h"),
    ("Boleh diambil SEBELUM ATAU SELEPAS makan", "before_food_1h"),
    ("Kumur mulut selepas menggunakan alat ini", "gargle")])  # rinse after an inhaler, not a gargle medicine
def test_myphis_wording_never_calls_for_the_opposite(text, never):
    assert never not in usp.keyword_names(text)


def test_usp_keywords_draw_on_the_label_with_words(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", _every_gif()))
    t = PhraseTable.load(MASTER_PATH, tmp_path / "local.csv")
    t.add_local(__import__("labelkita.model", fromlist=["PhraseEntry"]).PhraseEntry(
        key="Boleh menyebabkan mengantuk", kind="phrase", zh="可能引起嗜睡", ta="தூக்கம் வரலாம்"))
    lab = _with(real, 1, notes="Boleh menyebabkan mengantuk.")
    [c] = build_labels([lab], Language.CHINESE, Layout.STANDARD, t, "usp")
    assert "usp:24" in c.pictograms and "可能引起嗜睡" in dict(c.lines)["notes"]
    [ours] = build_labels([lab], Language.CHINESE, Layout.STANDARD, t)
    assert not any(p.startswith("usp:") for p in ours.pictograms)


def test_usp_indication_pictures_for_three_conditions_only(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", _every_gif()))
    t = PhraseTable.load(MASTER_PATH, None)
    for ind, pic in (("Tekanan Darah Tinggi", "usp:60"), ("Sakit jantung", "usp:75"),
                     ("Migrain / Sakit kepala", "usp:74"), ("Asma / Lelah", None), ("gastrik", None)):
        [c] = build_labels([_with(real, 4, indication=ind)], Language.CHINESE, Layout.STANDARD, t, "usp")
        assert (pic in c.pictograms) if pic else not c.pictograms, ind
        [ours] = build_labels([_with(real, 4, indication=ind)], Language.CHINESE, Layout.STANDARD, t)
        assert not any(p.startswith("usp:") for p in ours.pictograms)


def test_wash_before_and_after_with_suppository_is_one_usp_picture(home, tmp_path, real, monkeypatch):
    monkeypatch.setattr(usp, "USE_COMBINED", True)
    usp.import_zip(make_zip(tmp_path / "p.zip", _every_gif()))
    t = PhraseTable.load(MASTER_PATH, None)
    [c] = build_labels([real[2]], Language.CHINESE, Layout.STANDARD, t, "usp")
    assert c.pictograms == ["usp:28"]  # wash hands / insert into rectum / wash hands again
    [c] = build_labels([_with(real, 2, notes="")], Language.CHINESE, Layout.STANDARD, t, "usp")
    assert c.pictograms == ["usp:27"]  # no washing instruction: just insert


def test_wash_before_and_after_falls_back_to_two_pictures_without_the_combined_gif(home, tmp_path, real, monkeypatch):
    monkeypatch.setattr(usp, "USE_COMBINED", True)
    usp.import_zip(make_zip(tmp_path / "p.zip", all_usp_gifs()))
    [c] = build_labels([real[2]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(MASTER_PATH, None), "usp")
    assert c.pictograms == ["usp:27", "usp:41"]


def test_wash_and_use_stay_two_pictures_while_combined_is_off(home, tmp_path, real):
    usp.import_zip(make_zip(tmp_path / "p.zip", _every_gif()))
    [c] = build_labels([real[2]], Language.CHINESE, Layout.STANDARD, PhraseTable.load(MASTER_PATH, None), "usp")
    assert c.pictograms == ["usp:27", "usp:41"]
