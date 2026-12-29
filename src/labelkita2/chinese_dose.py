"""LabelKita 2.0: the dose line in Chinese counting words, digits kept (design B, Zar 2026-12-17).

This is NOT translation. Only a tiny fixed set is ever printed: 每次 (each time), 每天 (each day),
次 (times), a measure word per unit, and 需要时使用 (when needed). The numbers are MyPhIS's digits,
copied as they are. A dose line that is not exactly
"[verb] <dose> <unit> [<n> kali sehari] [<time of day>][, bila perlu]" with a unit below (time of day:
day_times.py, e.g. "setiap pagi") stays in Malay, and the screen says so. The wording is a DRAFT until a
Chinese-reading pharmacist has checked it: flip VERIFIED then.
"""
from __future__ import annotations

import re

from .day_times import day_times

VERIFIED = False

EACH_TIME = "每次"
EACH_DAY = "每天"
TIMES = "次"
WHEN_NEEDED = "需要时使用"

# MyPhIS unit (lower case) -> measure word. Anything else is not in the set.
MEASURE = {"biji": "粒", "kapsul": "粒", "supp": "粒", "titis": "滴", "puff": "喷",
           "unit": "单位", "ml": "毫升"}

# Times of day, used alone ("早上") or, when MyPhIS says "setiap", after EACH_DAY ("每天早上").
TIME_OF_DAY = {"morning": "早上", "noon": "中午", "evening": "傍晚", "night": "晚上", "bedtime": "睡前"}

_LINE = re.compile(
    r"^(?:[A-Za-z]+ )?(?P<dose>\d+ \d+/\d+|[\d½¼¾.\/]+) (?P<unit>[^\d\s½¼¾.\/,]\S*?)"
    r"(?: (?P<tpd>\d+) kali sehari)?(?P<when>,? (?!bila perlu)\D+?)?(?P<prn>,? bila perlu)?$", re.IGNORECASE)


def chinese_dose(dose_line: str) -> str | None:
    """The Chinese dose text (lines separated by newlines), or None if the line is not in the set."""
    m = _LINE.match(" ".join(dose_line.split()))
    if not m:
        return None
    word = MEASURE.get(m["unit"].lower())
    if not word:
        return None
    when = day_times(m["when"]) if m["when"] else None
    if m["when"] and when is None:
        return None
    parts = [f"{EACH_TIME} {m['dose']} {word}"]
    if m["tpd"]:
        parts.append(f"{EACH_DAY} {m['tpd']} {TIMES}")
    if when:
        words = "、".join(TIME_OF_DAY[t] for t in when.times)
        parts.append(f"{EACH_DAY}{words}" if when.every and not m["tpd"] else words)
    if m["prn"]:
        parts.append(WHEN_NEEDED)
    return "\n".join(parts)


_MEAL_TAIL = re.compile(r"^(?P<head>.+?),? (?P<meal>(?:sila )?(?:(?:ambil|makan) ubat )?(?:sebelum|selepas|lepas) makan)$",
                        re.IGNORECASE)


def split_meal(dose_line: str) -> tuple[str, str]:
    """("1 biji setiap pagi", "ambil ubat selepas makan") for a dose line that ends in plain meal
    wording, so the numbers can still be shown in Chinese; the meal words stay in Malay."""
    line = " ".join(dose_line.split())
    m = _MEAL_TAIL.match(line)
    return (m["head"], m["meal"]) if m else (line, "")
