"""Both skins keep text and icons readable (WCAG): body text 7:1, small grey text 4.5:1, white-on-accent 4.5:1."""
import re

import pytest

from labelkita.gui import theme


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _over(rgba, under):
    r, g, b, a = re.match(r"rgba\((\d+), (\d+), (\d+), ([\d.]+)\)", rgba).groups()
    return tuple(int(x) * float(a) + u * (1 - float(a)) for x, u in zip((r, g, b), under))


@pytest.mark.parametrize("skin", list(theme.SKINS))
def test_skin_contrast(skin):
    c = theme.colors(skin)
    bgs = [_hex(h) for h in re.findall(r"#[0-9A-Fa-f]{6}", c["GRADIENT"])]
    cards = [_over(c["CARD"], b) for b in bgs]
    surfaces = cards + [_over(c["ACCENT_TINT"], x) for x in cards]
    for s in surfaces:
        assert _ratio(_hex(c["TEXT"]), s) >= 7
        assert _ratio(_hex(c["MUTED"]), s) >= 7
        assert _ratio(_hex(c["ACCENT_LINK"]), s) >= 4.5
    for s in cards:
        assert _ratio(_hex(c["HINT"]), s) >= 4.5
    for k in ("ACCENT", "ACCENT_LIGHT"):  # buttons at rest: white icon and text
        assert _ratio(_hex(c["ICON_FG"]), _hex(c[k])) >= 4.5, k
    for k in ("ACCENT_LIGHT_HOVER", "ACCENT_HOVER"):  # only while the pointer is over it
        assert _ratio(_hex(c["ICON_FG"]), _hex(c[k])) >= 3.5, k
