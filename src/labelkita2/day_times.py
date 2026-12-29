"""Times of day in MyPhIS's own words ("setiap pagi", "pada waktu malam", "sebelum tidur").

Strict on purpose: every word must be on the list below. Wording such as "setiap hari Isnin pagi" or
"selang sehari pada waktu pagi" gives None, because a plain "Take in the morning" picture could make a
weekly medicine look like a daily one."""
from __future__ import annotations

import re
from dataclasses import dataclass

_TIME = {"pagi": "morning", "tengahari": "noon", "petang": "evening", "malam": "night", "sebelum tidur": "bedtime"}
_EVERY = r"(?:setiap hari|tiap-tiap hari|tiap hari|setiap|tiap-tiap|tiap)"
_ONE = r"(?:pagi|tengahari|petang|malam|sebelum tidur)"
_PART = rf"(?:(?:pada )?(?:{_EVERY} )?(?:pada )?(?:(?:waktu|sebelah) )?{_ONE})"
_TIMES = re.compile(rf"^{_PART}(?:(?: dan | & |, ?| / ?|/){_PART})*$")
_DOSE = re.compile(r"^(?:[a-z]+ )?(?:\d+ \d+/\d+|[\d½¼¾./]+) [^\d\s,]+ ")  # "[ambil] 1 biji " in front
PICTURES = {"morning": "morning", "noon": "noon", "evening": "evening", "night": "night", "bedtime": "night"}


@dataclass(frozen=True)
class DayTimes:
    times: tuple[str, ...]  # of morning, noon, evening, night, bedtime
    every: bool             # MyPhIS says "setiap" / "tiap"


def day_times(text: str) -> DayTimes | None:
    t = " ".join(text.lower().split()).strip(" .,").replace("tengah hari", "tengahari")
    t = _DOSE.sub("", t)
    if not _TIMES.match(t):
        return None
    found = tuple(dict.fromkeys(_TIME[m] for m in re.findall(_ONE, t)))
    return DayTimes(found, bool(re.search(_EVERY, t)))


_MEAL = re.compile(r"\b(?P<when>sebelum|selepas|lepas) makan$", re.IGNORECASE)


def word_pictures(text: str) -> list[str]:
    """Pictogram names a MyPhIS wording outside the phrase list calls for (translate.build_labels).
    USP has no noon, evening or plain before/after-meals picture: naming them gets the wording marked
    "no USP picture" on screen."""
    dt = day_times(text)
    if dt:
        return list(dict.fromkeys(PICTURES[t] for t in dt.times))
    m = _MEAL.search(" ".join(text.split()).strip(" ."))
    if m and not re.search(r"\bjam\b|\bjangan\b", text, re.IGNORECASE):
        return ["before_food" if m["when"].lower() == "sebelum" else "after_food"]
    return []
