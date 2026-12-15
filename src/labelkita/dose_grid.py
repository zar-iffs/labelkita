"""The dose grid: morning, noon, evening and night, with the number of tablets for each
time or an X (adapted from the Malaysian pictogram study, Clinical Epidemiology and Global
Health 2025).

Shown only for tablets and capsules with a whole "n kali sehari" frequency, never for
"bila perlu". If PhIS names the times (pagi, tengahari, petang, malam), those are ticked,
but only when their number matches the frequency; otherwise the default rule below is
used. Anything unclear means no grid, never a guess.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

TIMES = ("morning", "noon", "evening", "night")
# Times ticked when PhIS gives only "n kali sehari" (to be confirmed by the pharmacists).
DEFAULT_RULE: dict[int, tuple[str, ...]] = {
    1: ("morning",),
    2: ("morning", "night"),
    3: ("morning", "noon", "night"),
    4: TIMES,
}
GRID_UNITS = {"biji", "kapsul", "tablet", "tab", "cap"}
NO_GRID_PICTOGRAMS = {"as_needed", "every_few_hours"}
ROLE = "dose_grid"
ASPECT = 99 / 60  # width / height of the drawing


def dose_grid(dose: str, unit: str, tpd: str | None, pictograms: list[str]) -> str:
    """The grid as "n|n|n|n" (one cell per time, "" = not this time), or "" for no grid."""
    if not dose or not tpd or not tpd.isdigit() or unit.casefold() not in GRID_UNITS:
        return ""
    if NO_GRID_PICTOGRAMS & set(pictograms):
        return ""
    n = int(tpd)
    named = [t for t in TIMES if t in pictograms]
    if named:
        if len(named) != n:
            return ""
        times = tuple(named)
    elif n in DEFAULT_RULE:
        times = DEFAULT_RULE[n]
    else:
        return ""
    return "|".join(dose if t in times else "" for t in TIMES)


_S = 'stroke="#000" stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round"'


def _sun_rise(x):
    return (f'<path d="M{x+3} 26 H{x+21}" {_S}/><path d="M{x+6} 26 A6 6 0 0 1 {x+18} 26" fill="#000"/>'
            f'<path d="M{x+12} 14 V17 M{x+4} 18 L{x+6.5} 20.5 M{x+20} 18 L{x+17.5} 20.5" {_S}/>')


def _sun(x):
    rays = [(1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)]
    return f'<circle cx="{x+12}" cy="16" r="4.5" fill="#000"/>' + "".join(
        f'<path d="M{x+12+7*c:.1f} {16+7*s:.1f} L{x+12+9.5*c:.1f} {16+9.5*s:.1f}" {_S}/>' for c, s in rays)


def _sunset(x):
    return (f'<path d="M{x+3} 22 H{x+21} M{x+6} 26 H{x+18}" {_S}/>'
            f'<path d="M{x+7} 22 A5 5 0 0 1 {x+17} 22" fill="#000"/>')


def _moon(x):
    return (f'<path d="M{x+14} 8 A8 8 0 1 0 {x+19} 21 A6.3 6.3 0 1 1 {x+14} 8 Z" fill="#000"/>'
            f'<circle cx="{x+19}" cy="9" r="1.3" fill="#000"/>')


def grid_svg(cells: str) -> bytes:
    values = cells.split("|")
    w = 4 * 24 + 3
    body = [f'<rect x="1.5" y="1.5" width="{w-3}" height="57" rx="6" fill="#fff" stroke="#000" stroke-width="3"/>',
            f'<path d="M1.5 31 H{w-1.5}" stroke="#000" stroke-width="2"/>']
    for i, draw in enumerate((_sun_rise, _sun, _sunset, _moon)):
        x = 1.5 + i * 24
        if i:
            body.append(f'<path d="M{x} 1.5 V58.5" stroke="#000" stroke-width="2"/>')
        body.append(draw(x))
        v = values[i] if i < len(values) else ""
        if v:
            size = 22 if len(v) == 1 else max(9, 30 // len(v) + 4)
            body.append(f'<text x="{x+12}" y="{45 + size*0.36:.1f}" font-family="Noto Sans" font-weight="bold" '
                        f'font-size="{size}" text-anchor="middle">{escape(v)}</text>')
        else:
            body.append(f'<path d="M{x+7} 38 L{x+17} 52 M{x+17} 38 L{x+7} 52" stroke="#000" stroke-width="3" '
                        'stroke-linecap="round"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 60">' + "".join(body) + "</svg>").encode()
