import io
import unicodedata
import os
from dataclasses import replace

import pdfplumber
import pytest

from labelkita.layout import DoesNotFit, LabelSize, layout_label, layout_labels
from labelkita.model import Language, Layout
from labelkita.phis_reader import read_phis_pdf
from labelkita.phrases import MASTER_PATH, PhraseTable
from labelkita.render import render_pdf_bytes, render_preview
from functools import partial

from labelkita.translate import build_labels as _build_labels

# These tests cover the layout without picture first, which the 8 x 6 cm FiSiCien label keeps.
# Picture first (the 9 x 6 cm default) is covered in test_picture_first.py.
build_labels = partial(_build_labels, picture_first=False)
from conftest import FIX

PICTOS = ["morning", "noon", "evening", "night", "before_food",
          "after_food", "with_food", "as_needed", "do_not_chew", "finish_course"]


@pytest.fixture(scope="module")
def labels():
    return read_phis_pdf(FIX / "sample-3-meds.pdf")


@pytest.fixture(scope="module")
def table():
    return PhraseTable.load(MASTER_PATH, None)


def content(labels, table, lang, layout, i=0):
    return build_labels([labels[i]], lang, layout, table)


def pdf_of(contents, size=LabelSize.STANDARD_90x60):
    return render_pdf_bytes([layout_label(c, size) for c in contents], size)


def text_of(pdf: bytes) -> str:
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        # NFKC: CJK fonts map some glyphs to Kangxi radical code points in the PDF text layer
        return unicodedata.normalize("NFKC", "".join(pg.extract_text() or "" for pg in p.pages).replace("\n", ""))


def test_page_size_matches_label(qapp, labels, table):
    pdf = pdf_of(content(labels, table, Language.CHINESE, Layout.STANDARD))
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        assert len(p.pages) == 1
        assert round(p.pages[0].width) == 255 and round(p.pages[0].height) == 170


def test_fisicien_size(qapp, labels, table):
    pdf = pdf_of(content(labels, table, Language.CHINESE, Layout.STANDARD), LabelSize.FISICIEN_80x60)
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        assert round(p.pages[0].width) == 227 and round(p.pages[0].height) == 170


def test_low_vision_produces_two_pages(qapp, labels, table):
    pdf = pdf_of(content(labels, table, Language.CHINESE, Layout.LOW_VISION))
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        assert len(p.pages) == 2


def test_chinese_and_tamil_text_extractable_from_output(qapp, labels, table):
    assert "饭后服用" in text_of(pdf_of(content(labels, table, Language.CHINESE, Layout.STANDARD)))
    assert "60 biji" in text_of(pdf_of(content(labels, table, Language.CHINESE, Layout.STANDARD)))


def test_tamil_renders_with_tamil_font(qapp, labels, table):
    pdf = pdf_of(content(labels, table, Language.TAMIL, Layout.STANDARD))
    with pdfplumber.open(io.BytesIO(pdf)) as p:
        fonts = {c["fontname"] for c in p.pages[0].chars}
    assert any("Tamil" in f for f in fonts)


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.MALAY, Language.CHINESE, Language.TAMIL])
@pytest.mark.parametrize("i", [0, 1, 2])
def test_no_boxes_overlap_and_all_inside_label(qapp, labels, table, layout, lang, i):
    for c in content(labels, table, lang, layout, i):
        placed = layout_label(c, LabelSize.STANDARD_90x60)
        boxes = [t.rect for t in placed.texts] + [p.rect for p in placed.pictograms]
        for b in boxes:
            assert b.left() >= 1.9 and b.top() >= 1.9 and b.right() <= 88.1 and b.bottom() <= 58.1
        for a_i, a in enumerate(boxes):
            for b in boxes[a_i + 1:]:
                assert not a.adjusted(0.05, 0.05, -0.05, -0.05).intersects(b), (a, b)


def test_every_line_is_placed(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.STANDARD)[0]
    placed = layout_label(c, LabelSize.STANDARD_90x60)
    assert [(t.role, t.text.replace("\n", "").replace("\u00a0", " ")) for t in placed.texts] == [l for l in c.lines if l[1]]


def test_long_text_shrinks_but_not_below_minimum(qapp, labels, table):
    c = content(labels, table, Language.TAMIL, Layout.LOW_VISION)[1]
    long = replace(c, lines=[(r, t + " " + t if r == "dose" else t) for r, t in c.lines])
    placed = layout_label(long, LabelSize.STANDARD_90x60)
    sizes = [t.point_size for t in placed.texts if t.role == "dose"]
    assert sizes and all(ps >= 12 for ps in sizes)


def test_low_vision_instruction_is_large(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.LOW_VISION)[1]
    placed = layout_label(c, LabelSize.STANDARD_90x60)
    size = {t.role: t.point_size for t in placed.texts}
    assert size["dose"] >= 16 and size["instruction"] >= 14


def test_low_vision_second_label_puts_instructions_first(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.LOW_VISION)[1]
    size = {t.role: t.point_size for t in layout_label(c, LabelSize.STANDARD_90x60).texts}
    assert size["drug"] < size["instruction"] < size["dose"] or size["drug"] < size["dose"]
    assert size["drug"] <= 10


@pytest.mark.parametrize("layout, min_mm", [(Layout.STANDARD, 10.9), (Layout.LOW_VISION, 14.9)])
def test_pictograms_are_big(qapp, labels, table, layout, min_mm):
    out = content(labels, table, Language.CHINESE, layout)
    placed = layout_label(out[-1], LabelSize.STANDARD_90x60)
    assert placed.pictograms and all(p.rect.width() >= min_mm for p in placed.pictograms)


def test_dose_numbers_are_bigger_than_other_text(qapp, labels, table):
    for layout in Layout:
        c = content(labels, table, Language.TAMIL, layout)[-1]
        size = {t.role: t.point_size for t in layout_label(c, LabelSize.STANDARD_90x60).texts}
        assert size["dose"] >= max(v for r, v in size.items() if r != "dose")


def test_text_that_cannot_fit_raises(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.STANDARD)[0]
    huge = replace(c, lines=[(r, (t + " ") * 40 if r == "drug" else t) for r, t in c.lines])
    with pytest.raises(DoesNotFit, match="drug"):
        layout_label(huge, LabelSize.FISICIEN_80x60)


def test_pictograms_placed_and_all_svgs_exist(qapp, labels, table):
    from labelkita.render import PICTOGRAM_DIR
    for name in PICTOS:
        assert (PICTOGRAM_DIR / f"{name}.svg").exists(), name
    c = content(labels, table, Language.CHINESE, Layout.STANDARD)[0]
    placed = layout_label(c, LabelSize.STANDARD_90x60)
    assert [p.name for p in placed.pictograms] == c.pictograms
    assert all(p.rect.width() >= 10.9 for p in placed.pictograms)


def test_unknown_pictogram_is_skipped_not_crash(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.STANDARD)[0]
    c2 = replace(c, pictograms=c.pictograms + ["no_such_icon"])
    render_pdf_bytes([layout_label(c2, LabelSize.STANDARD_90x60)], LabelSize.STANDARD_90x60)


def test_preview_image_has_label_aspect(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.STANDARD)[0]
    img = render_preview(layout_label(c, LabelSize.STANDARD_90x60), 150)
    assert abs(img.width() / img.height() - 1.5) < 0.02


def test_render_writes_no_files(qapp, labels, table, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    pdf_of(content(labels, table, Language.CHINESE, Layout.LOW_VISION))
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("dpi", [203, 300, 600])
@pytest.mark.parametrize("lang", [Language.TAMIL, Language.CHINESE, Language.MALAY])
@pytest.mark.parametrize("layout", list(Layout))
def test_drawn_text_needs_no_more_room_than_measured(qapp, labels, table, dpi, lang, layout):
    """Clipping guard: on any printer resolution, each text block fits its rect."""
    from labelkita.render import needed_height_mm
    for i in range(3):
        for c in content(labels, table, lang, layout, i):
            for t in layout_label(c, LabelSize.STANDARD_90x60).texts:
                assert needed_height_mm(t, dpi) <= t.rect.height() + 0.01, (t.role, t.text, dpi)


def test_long_dose_line_breaks_at_the_comma_not_inside_a_number(qapp, labels, table):
    c = content(labels, table, Language.CHINESE, Layout.LOW_VISION)[1]
    dose = [t for t in layout_label(c, LabelSize.STANDARD_90x60).texts if t.role == "dose"][0]
    assert dose.text.replace("\n", "") == "每次1粒，每天2次"
    assert all(not part[-1].isdigit() for part in dose.text.split("\n")[:-1])  # never "2" then "次"


def test_numbers_stay_with_their_word_in_tamil(qapp, labels, table):
    c = content(labels, table, Language.TAMIL, Layout.STANDARD)[0]
    dose = [t for t in layout_label(c, LabelSize.STANDARD_90x60).texts if t.role == "dose"][0]
    assert "1 மாத்திரை" in dose.text and "2 முறை" in dose.text


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
def test_pictogram_captions_sit_under_their_pictogram(qapp, table, lang, layout):
    insulin = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")[0]
    for size in LabelSize:
        c = build_labels([insulin], lang, layout, table)[-1]
        placed = layout_label(c, size)
        caps = {p.name: p for p in placed.pictograms if p.caption}
        assert set(caps) == {"before_food_30min", "refrigerate"}
        for p in caps.values():
            assert abs(p.caption_rect.top() - p.rect.bottom()) < 1e-6
            assert p.caption_rect.bottom() <= size.height
            text_right = max(t.rect.right() for t in placed.texts)
            assert p.caption_rect.left() >= text_right - 0.6
        assert "30" in text_of(render_pdf_bytes([placed], size)).split("Penfill", 1)[1]  # Tamil glyphs don't extract cleanly


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_real_labels_fit_with_dose_grid(qapp, table, lang, layout):
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    for size in LabelSize:
        for placed in layout_labels(build_labels(real, lang, layout, table), size):
            for t in placed.texts:
                assert t.rect.bottom() <= size.height and t.rect.right() <= size.width


def test_caption_too_long_to_read_is_left_off(qapp, table):
    insulin = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")[0]
    c = build_labels([insulin], Language.CHINESE, Layout.STANDARD, table)[0]
    c = replace(c, captions={**c.captions, "before_food_30min": "a very long caption that cannot be read"})
    caps = {p.name: p.caption for p in layout_label(c, LabelSize.STANDARD_90x60).pictograms}
    assert caps["before_food_30min"] == "" and caps["refrigerate"] == "2-8°C"


def test_low_vision_notes_move_to_label_one_only_when_label_two_is_full(qapp, table):
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    contents = build_labels([real[2]], Language.TAMIL, Layout.LOW_VISION, table)
    roomy = layout_labels(contents, LabelSize.STANDARD_90x60)
    assert "notes" in {t.role for t in roomy[1].texts} and "notes" not in {t.role for t in roomy[0].texts}
    tight = layout_labels(contents, LabelSize.FISICIEN_80x60)
    assert "notes" in {t.role for t in tight[0].texts} and "notes" not in {t.role for t in tight[1].texts}


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
def test_bigger_pictograms_never_make_words_smaller(qapp, table, lang, layout):
    """Pictograms only grow into room the words don't need: every key line keeps the size it has
    with floor-size pictograms (the small print may shrink to its own minimum)."""
    from labelkita import layout as L
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    for size in LabelSize:
        for c in build_labels(real, lang, layout, table):
            if not c.pictograms:
                continue
            try:
                placed = layout_label(c, size)
                base = L._layout_at(c, size, L.PICTO_FLOOR_MM[layout])
            except DoesNotFit:
                continue  # too full alone (notes move to label 1, or the grid is dropped): other tests
            if len(placed.texts) != len(base.texts):
                continue  # the grid was dropped from one of them
            assert all(a.point_size >= b.point_size - 1e-9 for a, b in zip(placed.texts, base.texts)
                       if a.role in L.KEY_ROLES)
            assert all(p.rect.width() <= max(L.PICTO_MM[layout], L.PICTO_BONUS_MM.get(layout, 0)) + 1e-6
                       for p in placed.pictograms)


@pytest.mark.parametrize("layout, at_least", [(Layout.STANDARD, 18.0), (Layout.LOW_VISION, 18.0)])
def test_pictograms_grow_where_there_is_room(qapp, table, layout, at_least):
    ear_drops = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")[3]  # one pictogram, short wording
    c = build_labels([ear_drops], Language.CHINESE, layout, table)[-1]
    placed = layout_label(c, LabelSize.STANDARD_90x60)
    assert placed.pictograms and all(p.rect.width() >= at_least for p in placed.pictograms)


# --- indication tag (2026-12-16) ---

LONG_IND = "Darah tinggi dan pencegahan serangan jantung"


def _long_indication_table(tmp_path):
    from labelkita.model import PhraseEntry
    t = PhraseTable.load(MASTER_PATH, tmp_path / "local.csv")
    t.add_local(PhraseEntry(kind="indication", key=LONG_IND, zh="高血压及预防心脏病发作",
                            ta="உயர் இரத்த அழுத்தம் மற்றும் மாரடைப்பு தடுப்பு", plain_ms=LONG_IND, added_by="test"))
    return t


def test_indication_is_a_tag_with_room_for_its_frame(qapp, labels, table):
    from labelkita import layout as L
    placed = layout_label(content(labels, table, Language.CHINESE, Layout.STANDARD)[0], LabelSize.STANDARD_90x60)
    [tag] = [t for t in placed.texts if t.role == "indication"]
    assert tag.tag and not any(t.tag for t in placed.texts if t.role != "indication")
    inner_w = tag.rect.width() - 2 * (L.TAG_PAD_X + L.TAG_FRAME)
    text_h = L._height_mm(tag.text, tag.point_size, True, inner_w)
    assert tag.rect.height() == pytest.approx(text_h + 2 * (L.TAG_PAD_Y + L.TAG_FRAME), abs=0.01)
    assert placed.tag_style == "outline"


@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_tag_style_never_changes_layout(qapp, table, lang, layout):
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    contents = build_labels(real, lang, layout, table)
    a = layout_labels(contents, LabelSize.FISICIEN_80x60, "outline")
    b = layout_labels(contents, LabelSize.FISICIEN_80x60, "black")
    assert [p.tag_style for p in b] == ["black"] * len(b)
    assert [[(t.rect, t.point_size, t.text) for t in p.texts] for p in a] == \
           [[(t.rect, t.point_size, t.text) for t in p.texts] for p in b]


@pytest.mark.parametrize("size", list(LabelSize))
@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL, Language.MALAY])
def test_long_indication_never_refuses_a_real_label(qapp, tmp_path, lang, layout, size):
    real = [replace(l, indication=LONG_IND) for l in read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")]
    placed = layout_labels(build_labels(real, lang, layout, _long_indication_table(tmp_path)), size)
    per = 2 if layout is Layout.LOW_VISION else 1
    for k in range(len(real)):
        assert "indication" in {t.role for t in placed[k * per].texts}  # never lost from label 1


def test_low_vision_label_two_drops_indication_repeat_before_refusing(qapp, table):
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    first, second = build_labels([real[2]], Language.TAMIL, Layout.LOW_VISION, table)
    huge = " ".join(["உயர் இரத்த அழுத்தம் மற்றும் மாரடைப்பு தடுப்பு"] * 6)
    second = replace(second, lines=[(r, huge if r == "indication" else t) for r, t in second.lines])
    a, b = layout_labels([first, second], LabelSize.FISICIEN_80x60)
    assert "indication" in {t.role for t in a.texts}
    assert "indication" not in {t.role for t in b.texts} and "dose" in {t.role for t in b.texts}
    # with room, the repeat stays
    a, b = layout_labels(build_labels([real[4]], Language.TAMIL, Layout.LOW_VISION, table), LabelSize.STANDARD_90x60)
    assert "indication" in {t.role for t in b.texts}


def test_indication_sizes(qapp):
    from labelkita import layout as L
    from labelkita.layout import Style
    assert L.STYLES[Layout.STANDARD]["indication"] == Style(9, 5, bold=True)
    assert L.STYLES[Layout.LOW_VISION]["indication"] == Style(16, 12, bold=True)
    assert L.LOW_VISION_SECOND["indication"] == Style(11, 5, bold=True)


def _tag_and_image(labels, table, style):
    from labelkita import layout as L
    placed = layout_labels(content(labels, table, Language.CHINESE, Layout.STANDARD), LabelSize.STANDARD_90x60, style)[0]
    [tag] = [t for t in placed.texts if t.role == "indication"]
    img = render_preview(placed, 300)
    k = 300 / 25.4
    y = (tag.rect.top() + tag.rect.height() / 2) * k
    px = lambda x_mm: img.pixelColor(round(x_mm * k), round(y)).lightness()  # noqa: E731
    return L, tag, px


def test_outline_tag_has_dark_frame_and_white_inside(qapp, labels, table):
    L, tag, px = _tag_and_image(labels, table, "outline")
    assert px(tag.rect.left() + L.TAG_FRAME / 2) < 64          # the frame
    assert px(tag.rect.left() + L.TAG_FRAME + L.TAG_PAD_X / 2) > 192  # padding inside the frame


def test_black_tag_is_filled(qapp, labels, table):
    L, tag, px = _tag_and_image(labels, table, "black")
    assert px(tag.rect.left() + L.TAG_FRAME / 2) < 64
    assert px(tag.rect.left() + L.TAG_FRAME + L.TAG_PAD_X / 2) < 64


@pytest.mark.parametrize("style", ["outline", "black"])
def test_tag_text_still_extractable_from_pdf(qapp, labels, table, style):
    placed = layout_labels(content(labels, table, Language.CHINESE, Layout.STANDARD), LabelSize.STANDARD_90x60, style)
    assert "糖尿病" in text_of(render_pdf_bytes(placed, LabelSize.STANDARD_90x60))


# --- final review fixes (2026-12-16) ---
VERY_LONG_IND = "Jangkitan saluran kencing dan pencegahan jangkitan berulang selepas pembedahan"


def _very_long_table(tmp_path):
    from labelkita.model import PhraseEntry
    t = PhraseTable.load(MASTER_PATH, tmp_path / "local.csv")
    t.add_local(PhraseEntry(kind="indication", key=VERY_LONG_IND, zh="尿路感染及术后预防反复感染",
                            ta="சிறுநீர் பாதை தொற்று மற்றும் அறுவை சிகிச்சைக்குப் பின் மீண்டும் வரும் தொற்றைத் தடுத்தல்",
                            plain_ms=VERY_LONG_IND, added_by="test"))
    return t


@pytest.mark.parametrize("med", [1, 3])
def test_low_vision_pair_drops_repeat_when_moving_notes_overfills_label_one(qapp, tmp_path, med):
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    lab = replace(real[med], indication=VERY_LONG_IND)
    a, b = layout_labels(build_labels([lab], Language.TAMIL, Layout.LOW_VISION, _very_long_table(tmp_path)),
                         LabelSize.FISICIEN_80x60)
    assert "indication" in {t.role for t in a.texts} and "dose" in {t.role for t in b.texts}


# With this 79-character indication, v0.1.5 (before the tag) already refused these Tamil 80x60 labels;
# every other one must print. (Extreme lengths can still refuse: the app then suggests the 9 x 6 cm label.)
ALREADY_REFUSED_IN_V015 = {(Layout.LOW_VISION, 2)}  # (the hearing layout, also refused, is gone)


@pytest.mark.parametrize("size", list(LabelSize))
@pytest.mark.parametrize("layout", list(Layout))
@pytest.mark.parametrize("lang", [Language.CHINESE, Language.TAMIL])
def test_very_long_indication_prints_wherever_v015_printed(qapp, tmp_path, lang, layout, size):
    real = [replace(l, indication=VERY_LONG_IND) for l in read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")]
    table = _very_long_table(tmp_path)
    for k, lab in enumerate(real):
        contents = build_labels([lab], lang, layout, table)
        if lang is Language.TAMIL and size is LabelSize.FISICIEN_80x60 and (layout, k) in ALREADY_REFUSED_IN_V015:
            continue
        placed = layout_labels(contents, size)
        assert "indication" in {t.role for t in placed[0].texts}


def test_room_left_over_goes_to_the_dose_line(qapp, table):
    """Declutter: where a label has room to spare, its dose line grows past its usual size (never
    past GROW_PT), and the text still fits its rect on any printer."""
    from labelkita import layout as L
    from labelkita.render import needed_height_mm
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    grew = 0
    for lang in (Language.CHINESE, Language.TAMIL):
        for layout in Layout:
            for size in LabelSize:
                for placed in layout_labels(build_labels(real, lang, layout, table), size):
                    for t in placed.texts:
                        assert needed_height_mm(t, 203) <= t.rect.height() + 0.01, (t.role, t.text)
                        if t.role == "dose":
                            assert t.point_size <= L.GROW_PT[layout]["dose"]
                            grew += t.point_size > L.STYLES[layout]["dose"].pt
    # 8: the insulin's low-vision second label now spends its spare room on "do not freeze" words
    assert grew >= 8


def test_standard_pictures_grow_to_20mm_only_into_room_no_words_need(qapp, table):
    """One Standard label (2026-12-16, the hearing layout was folded into it): pictures may grow
    past 16 mm up to 20 mm, but every line of words stays exactly as big as with 16 mm pictures."""
    from labelkita import layout as L
    real = read_phis_pdf(FIX / "phis-real-anon-5-meds.pdf")
    bigger = 0
    for lang in (Language.CHINESE, Language.TAMIL, Language.MALAY):
        for size in LabelSize:
            for c in build_labels(real, lang, Layout.STANDARD, table):
                new = layout_label(c, size)
                saved = dict(L.PICTO_BONUS_MM)
                L.PICTO_BONUS_MM.clear()
                try:
                    old = layout_label(c, size)
                finally:
                    L.PICTO_BONUS_MM.update(saved)
                assert [(t.role, t.text, t.point_size) for t in new.texts] == \
                       [(t.role, t.text, t.point_size) for t in old.texts]
                if new.pictograms:
                    assert new.pictograms[0].rect.width() >= old.pictograms[0].rect.width() - 1e-6
                    assert new.pictograms[0].rect.width() <= 20.0 + 1e-6
                    bigger += new.pictograms[0].rect.width() > old.pictograms[0].rect.width() + 1e-6
    assert bigger >= 5


def test_there_is_no_hearing_layout_any_more():
    assert [l.value for l in Layout] == ["standard", "low_vision"]
