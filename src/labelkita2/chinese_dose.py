"""LabelKita 2.0: the dose line in Chinese counting words, digits kept (design B, Zar 2026-12-17).

This is NOT translation. Only a tiny fixed set is ever printed: 每次 (each time), 每天 (each day),
次 (times), a measure word per unit, and 需要时使用 (when needed). The numbers are MyPhIS's digits,
copied as they are. A dose line that is not exactly "[verb] <dose> <unit> [<n> kali sehari][, bila perlu]"
with a unit below stays in Malay, and the screen says so. The wording is a DRAFT until a
Chinese-reading pharmacist has checked it: flip VERIFIED then.
"""
from __future__ import annotations

import re

VERIFIED = False

EACH_TIME = "每次"
EACH_DAY = "每天"
TIMES = "次"
WHEN_NEEDED = "需要时使用"

# MyPhIS unit (lower case) -> measure word. Anything else is not in the set.
MEASURE = {"biji": "粒", "kapsul": "粒", "supp": "粒", "titis": "滴", "puff": "喷",
           "unit": "单位", "ml": "毫升"}

SET_SIZE = len(MEASURE) + 4  # the whole printable vocabulary, for the Help text

_LINE = re.compile(
    r"^(?:[A-Za-z]+ )?(?P<dose>\d+ \d+/\d+|[\d½¼¾.\/]+) (?P<unit>[^\d\s½¼¾.\/,]\S*?)"
    r"(?: (?P<tpd>\d+) kali sehari)?(?P<prn>,? bila perlu)?$", re.IGNORECASE)


def chinese_dose(dose_line: str) -> str | None:
    """The Chinese dose text (lines separated by newlines), or None if the line is not in the set."""
    m = _LINE.match(" ".join(dose_line.split()))
    if not m:
        return None
    word = MEASURE.get(m["unit"].lower())
    if not word:
        return None
    parts = [f"{EACH_TIME} {m['dose']} {word}"]
    if m["tpd"]:
        parts.append(f"{EACH_DAY} {m['tpd']} {TIMES}")
    if m["prn"]:
        parts.append(WHEN_NEEDED)
    return "\n".join(parts)
