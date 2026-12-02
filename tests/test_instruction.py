import pytest

from labelkita.instruction import parse_instruction


@pytest.mark.parametrize("lines, dose, unit, tpd, phrases", [
    (["Ambil 1 biji 2 kali sehari", "selepas makan"], "1", "biji", "2", ["selepas makan"]),
    (["Ambil 1 biji 1 kali sehari", "pada waktu malam"], "1", "biji", "1", ["pada waktu malam"]),
    (["Ambil ½ biji 2 kali sehari"], "½", "biji", "2", []),
    (["Ambil 5 ml 3 kali sehari", "selepas makan"], "5", "ml", "3", ["selepas makan"]),
    (["Ambil 2 biji bila perlu"], "2", "biji", None, ["bila perlu"]),
    (["Ambil 1 biji 1 kali sehari", "sebelum makan", "jangan kunyah"], "1", "biji", "1",
     ["sebelum makan", "jangan kunyah"]),
    (["Ambil 2.5 ml 2 kali sehari selepas makan"], "2.5", "ml", "2", ["selepas makan"]),
    (["Ambil 1/2 biji 1 kali sehari"], "1/2", "biji", "1", []),
])
def test_parse(lines, dose, unit, tpd, phrases):
    s = parse_instruction(lines)
    assert (s.dose, s.unit, s.times_per_day, s.phrases) == (dose, unit, tpd, phrases)


def test_unrecognised_first_line_keeps_whole_text_as_phrase():
    s = parse_instruction(["Sapu nipis pada kulit 2 kali sehari"])
    assert s.dose == "" and s.unit == "" and s.times_per_day is None
    assert s.phrases == ["Sapu nipis pada kulit 2 kali sehari"]


def test_extra_spaces_are_collapsed():
    s = parse_instruction(["Ambil  1 biji  2 kali sehari ", " selepas  makan"])
    assert (s.dose, s.times_per_day, s.phrases) == ("1", "2", ["selepas makan"])


def test_mixed_number_dose():                                        # review #5
    s = parse_instruction(["Ambil 1 1/2 biji 2 kali sehari"])
    assert (s.dose, s.unit, s.times_per_day) == ("1 1/2", "biji", "2")


def test_numeric_unit_is_never_accepted():                           # review #5
    s = parse_instruction(["Ambil 1 2/3 3/4 biji 2 kali sehari"])
    assert s.dose == "" and s.phrases == ["Ambil 1 2/3 3/4 biji 2 kali sehari"]
