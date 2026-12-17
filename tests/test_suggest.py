"""Suggest translation: offline helper, privacy guard, and the pharmacist-check rule."""
import json
import os
import sys
import textwrap
import zipfile

import pytest

from labelkita import suggest
from labelkita.model import Language
from test_gui import win  # noqa: F401 - shared main-window fixture


@pytest.fixture
def fake_helper(tmp_path, monkeypatch):
    """A stand-in for lk-translate that answers like the real one, logging what it was sent."""
    log = tmp_path / "sent.log"
    script = tmp_path / "fake_helper.py"
    script.write_text(textwrap.dedent(f"""
        import json, sys
        sys.stdout.reconfigure(encoding="utf-8"); sys.stdin.reconfigure(encoding="utf-8")
        print(json.dumps({{"ready": True, "model": "fake"}}), flush=True)
        for line in sys.stdin:
            req = json.loads(line)
            open({str(log)!r}, "a", encoding="utf-8").write(req["text"] + "\\n")
            out = {{"zh": "机器建议", "ta": "இயந்திர பரிந்துரை"}}
            print(json.dumps({{k: out[k] for k in req["targets"]}}, ensure_ascii=False), flush=True)
    """), encoding="utf-8")
    monkeypatch.setenv("LABELKITA_TRANSLATOR", f'"{sys.executable}" "{script}"')
    return log


def test_not_installed_without_helper(tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    monkeypatch.delenv("LABELKITA_TRANSLATOR", raising=False)
    assert not suggest.installed()
    with pytest.raises(suggest.SuggestError):
        suggest.Suggester().suggest("Habiskan ubat")


def test_suggester_talks_to_helper(fake_helper):
    s = suggest.Suggester()
    try:
        assert s.suggest("Habiskan  ubat", ["zh"]) == {"zh": "机器建议"}
        assert s.suggest("Habiskan ubat", ["zh", "ta"])["ta"] == "இயந்திர பரிந்துரை"
    finally:
        s.close()
    assert fake_helper.read_text(encoding="utf-8").splitlines() == ["Habiskan ubat", "Habiskan ubat"]


@pytest.mark.parametrize("text", ["900101-14-5678 ambil", "Ali 900101145678", "hubungi 012-345 6789"])
def test_patient_details_are_never_sent(fake_helper, text):
    s = suggest.Suggester()
    with pytest.raises(suggest.SuggestError, match="patient details"):
        s.suggest(text)
    s.close()
    assert not fake_helper.exists()


def test_install_from_zip(tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("LABELKITA_TRANSLATOR", raising=False)
    z = tmp_path / "pack.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("labelkita-translator-1/lk-translate/" + suggest.EXE_NAME, "exe")
        f.writestr("labelkita-translator-1/model/labelkita-model.json", json.dumps({"name": "x"}))
    suggest.install_from_zip(z)
    assert suggest.installed()
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as f:
        f.writestr("../evil.txt", "x")
    with pytest.raises(suggest.SuggestError, match="unsafe"):
        suggest.install_from_zip(bad)
    other = tmp_path / "other.zip"
    with zipfile.ZipFile(other, "w") as f:
        f.writestr("readme.txt", "x")
    with pytest.raises(suggest.SuggestError, match="not a LabelKita"):
        suggest.install_from_zip(other)
    assert suggest.installed()  # a bad zip changed nothing


def test_download_streams_to_file(tmp_path):
    import io

    class Resp(io.BytesIO):
        headers = {"Content-Length": str(3 << 20)}

    seen = []
    path = suggest.download_pack(lambda d, t: seen.append((d, t)), fetch=lambda req, timeout: Resp(b"x" * (3 << 20)))
    assert path.stat().st_size == 3 << 20 and seen[-1] == (3 << 20, 3 << 20)
    path.unlink()
    with pytest.raises(suggest.SuggestError, match="cancelled"):
        suggest.download_pack(cancelled=lambda: True, fetch=lambda req, timeout: Resp(b"x"))


def test_contribute_suggestion_needs_pharmacist_check(win, qtbot, fake_helper):
    from labelkita.gui.contribute_dialog import ContributeDialog
    d = ContributeDialog(win.table, win); qtbot.addWidget(d)
    d.kind_box.setCurrentIndex([k for k, _ in d.KINDS].index("phrase"))
    d.key_edit.setText("Kumur mulut selepas guna")
    d.ta_edit.setText("வாயைக் கொப்பளிக்கவும்")  # the pharmacist's own Tamil is never replaced
    d.name_edit.setText("Pharmacist A")
    d.suggest_translation()
    qtbot.waitUntil(lambda: d.zh_edit.text() == "机器建议", timeout=10000)
    assert d.ta_edit.text() == "வாயைக் கொப்பளிக்கவும்"
    assert d.checked_box.isVisibleTo(d) and not d.save_word_button.isEnabled()
    d.save_word()  # refused until ticked: the suggestion never reaches the phrase table unchecked
    assert win.table.lookup("phrase", "Kumur mulut selepas guna") is None
    d.zh_edit.setText("用后漱口")
    d.checked_box.setChecked(True)
    assert d.save_word_button.isEnabled()
    d.save_word()
    e = win.table.resolve("phrase", "Kumur mulut selepas guna", Language.CHINESE)
    assert e.zh == "用后漱口" and not e.verified and "machine suggestion, checked" in e.added_by
    assert not d.checked_box.isVisibleTo(d)
    d.done(0)


def test_contribute_offers_download_when_helper_missing(win, qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("LABELKITA_TRANSLATOR", raising=False)
    from labelkita.gui import contribute_dialog
    offered = []
    d = contribute_dialog.ContributeDialog(win.table, win); qtbot.addWidget(d)
    monkeypatch.setattr(d, "_offer_helper", lambda: offered.append(True))
    d.key_edit.setText("Habiskan ubat")
    d.suggest_translation()
    assert offered and d.zh_edit.text() == ""
