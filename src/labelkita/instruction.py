"""Split a MyPhIS instruction into slots: dose, unit, times per day, and phrases to look up.

Numbers are carried exactly as printed; they are never translated or recomputed.
"""
from __future__ import annotations

import re

from .model import InstructionSlots

# "<verb> <dose> <unit> [<n> kali sehari][, <rest>]", e.g. "Suntik 1 unit 2 kali sehari"
_FIRST = re.compile(
    r"^(?P<verb>[A-Za-z]+) (?P<dose>\d+ \d+/\d+|[\d½¼¾.\/]+) (?P<unit>[^\d\s½¼¾.\/,][^\s,]*)"
    r"(?: (?P<tpd>\d+) kali sehari)?(?:,? (?P<rest>.+))?$", re.IGNORECASE)


def _clean(s: str) -> str:
    return " ".join(s.split())


def parse_instruction(lines: list[str]) -> InstructionSlots:
    cleaned = [c for c in (_clean(l) for l in lines) if c]
    if not cleaned:
        return InstructionSlots("", "", None, [])
    m = _FIRST.match(cleaned[0])
    if not m:
        return InstructionSlots("", "", None, cleaned)
    phrases = ([m["rest"]] if m["rest"] else []) + cleaned[1:]
    return InstructionSlots(m["dose"], m["unit"], m["tpd"], phrases, verb=m["verb"])
