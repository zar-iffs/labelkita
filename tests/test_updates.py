import io
import json
import zipfile
from urllib.error import URLError

import pytest

from labelkita.model import Language, PhraseEntry
from labelkita.phrases import PhraseTable
from labelkita.updates import UpdateError, apply_data_update, check_for_update, RELEASES_URL

HEADER = "kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n"


class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


def release(tag="v0.2.0"):
    return {"tag_name": tag, "body": "New phrases", "assets": [
        {"name": "labelkita-data.zip", "browser_download_url": "https://example.invalid/data.zip"},
        {"name": "labelkita-0.2.0-windows.zip", "browser_download_url": "https://example.invalid/app.zip"}]}


def test_newer_release_is_reported():
    seen = []
    def fetch(req, timeout=0):
        seen.append(req)
        return FakeResp(json.dumps(release()).encode())
    info = check_for_update("0.1.0", fetch=fetch)
    assert info.version == "0.2.0" and info.data_zip_url.endswith("data.zip") and info.notes == "New phrases"
    url = seen[0].full_url
    assert url == RELEASES_URL and "?" not in url and seen[0].data is None  # nothing about the user is sent


def test_same_version_is_none():
    assert check_for_update("0.2.0", fetch=lambda r, timeout=0: FakeResp(json.dumps(release()).encode())) is None


def test_no_internet_is_a_clear_error():
    def fetch(req, timeout=0):
        raise URLError("offline")
    with pytest.raises(UpdateError, match="No internet connection"):
        check_for_update("0.1.0", fetch=fetch)


def data_zip(csv_text: str, icons=("night",)) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("phrases.csv", csv_text)
        for i in icons:
            z.writestr(f"pictograms/{i}.svg", "<svg xmlns='http://www.w3.org/2000/svg'/>")
    return b.getvalue()


def test_update_merges_with_local_entries(tmp_path):
    data_dir = tmp_path / "data"
    local = tmp_path / "local.csv"
    t = PhraseTable.load(tmp_path / "none.csv", local)
    t.add_local(PhraseEntry(key="a", kind="phrase", zh="L-A", added_by="p"))
    t.add_local(PhraseEntry(key="b", kind="phrase", zh="L-B", added_by="p"))
    apply_data_update(data_zip(HEADER + "phrase,a,M-A,,,,,x,verifier\nphrase,c,M-C,,,,,x,\n"), data_dir)
    t2 = PhraseTable.load(data_dir / "phrases.csv", local)
    assert t2.resolve("phrase", "a", Language.CHINESE).zh == "M-A"   # verified master wins
    assert t2.resolve("phrase", "b", Language.CHINESE).zh == "L-B"   # local survives
    assert t2.resolve("phrase", "c", Language.CHINESE).zh == "M-C"
    assert (data_dir / "pictograms" / "night.svg").exists()


def test_corrupt_zip_changes_nothing(tmp_path):
    data_dir = tmp_path / "data"
    apply_data_update(data_zip(HEADER + "phrase,a,OLD,,,,,x,\n"), data_dir)
    with pytest.raises(UpdateError):
        apply_data_update(b"not a zip", data_dir)
    with pytest.raises(UpdateError):
        apply_data_update(data_zip("garbage without header"), data_dir)
    assert "OLD" in (data_dir / "phrases.csv").read_text(encoding="utf-8")


def test_zip_with_unsafe_paths_rejected(tmp_path):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("phrases.csv", HEADER)
        z.writestr("../evil.txt", "x")
    with pytest.raises(UpdateError):
        apply_data_update(b.getvalue(), tmp_path / "data")
    assert not (tmp_path / "evil.txt").exists()


def test_downloaded_pictograms_take_priority(tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita.render import pictogram_path, PICTOGRAM_DIR
    assert pictogram_path("night") == PICTOGRAM_DIR / "night.svg"
    apply_data_update(data_zip(HEADER, icons=("night", "brand_new")), tmp_path / "data")
    assert pictogram_path("night") == tmp_path / "data" / "pictograms" / "night.svg"
    assert pictogram_path("brand_new").exists()
    assert pictogram_path("nope") is None


def test_about_dialog_update_flow(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita.gui.about_dialog import AboutDialog
    zipped = data_zip(HEADER + "phrase,zz,新,,,,,x,v\n")

    def fetch(req, timeout=0):
        if req.full_url == RELEASES_URL:
            return FakeResp(json.dumps(release()).encode())
        return FakeResp(zipped)
    reloaded = []
    d = AboutDialog(PhraseTable.load(tmp_path / "x.csv", tmp_path / "local.csv"), on_data_updated=lambda: reloaded.append(1),
                    fetch=fetch)
    qtbot.addWidget(d)
    d.check_updates()
    assert reloaded == [1]
    assert "0.2.0" in d.status.text()
    assert (tmp_path / "data" / "phrases.csv").exists()


def test_about_dialog_offline_message(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita.gui.about_dialog import AboutDialog
    def fetch(req, timeout=0):
        raise URLError("x")
    d = AboutDialog(PhraseTable.load(tmp_path / "x.csv", None), on_data_updated=lambda: None, fetch=fetch)
    qtbot.addWidget(d)
    d.check_updates()
    assert "No internet" in d.status.text()


def test_about_dialog_export(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita.gui.about_dialog import AboutDialog
    t = PhraseTable.load(tmp_path / "x.csv", tmp_path / "local.csv")
    t.add_local(PhraseEntry(key="q", kind="phrase", zh="Q", added_by="p"))
    d = AboutDialog(t, on_data_updated=lambda: None)
    qtbot.addWidget(d)
    d.export_additions(tmp_path / "out.csv")
    assert "1 " in d.status.text() and (tmp_path / "out.csv").exists()


def test_update_with_broken_template_is_rejected(tmp_path):                 # review #3
    data_dir = tmp_path / "data"
    apply_data_update(data_zip(HEADER + "phrase,a,OLD,,,,,x,\n"), data_dir)
    with pytest.raises(UpdateError, match="dose_line"):
        apply_data_update(data_zip(HEADER + "template,dose_line,每次{dose}{unit},,,,,x,v\n"), data_dir)
    assert "OLD" in (data_dir / "phrases.csv").read_text(encoding="utf-8")


def test_app_zip_is_found_by_its_versioned_name():
    from labelkita.updates import APP_ASSET
    assert APP_ASSET.match("labelkita-0.1.0-windows.zip")
    assert APP_ASSET.match("labelkita-1.2.3-beta.1-windows.zip")
    assert not APP_ASSET.match("labelkita-data.zip")


# --- clear messages for the ways an update check fails in a clinic ---------------------------

def _http_error(code, headers=None):
    from urllib.error import HTTPError
    return HTTPError(RELEASES_URL, code, "x", headers or {}, io.BytesIO(b""))


def test_private_or_missing_repo_says_so_not_no_internet():
    def fetch(req, timeout=0):
        raise _http_error(404)
    with pytest.raises(UpdateError) as e:
        check_for_update("0.1.0", fetch=fetch)
    assert "private" in str(e.value) and "No internet" not in str(e.value)


def test_api_rate_limit_falls_back_to_the_releases_page():
    from labelkita.updates import LATEST_PAGE_URL

    class Redirected(FakeResp):
        def geturl(self):
            return "https://github.com/zar-iffs/labelkita/releases/tag/v0.3.0"

    def fetch(req, timeout=0):
        if req.full_url == RELEASES_URL:
            raise _http_error(403, {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1700000000"})
        assert req.full_url == LATEST_PAGE_URL
        return Redirected(b"")
    info = check_for_update("0.1.1", fetch=fetch)
    assert info.version == "0.3.0"
    assert info.data_zip_url.endswith("/releases/download/v0.3.0/labelkita-data.zip")
    assert info.app_zip_url.endswith("/releases/download/v0.3.0/labelkita-0.3.0-windows.zip")


def test_rate_limit_message_when_fallback_also_fails():
    def fetch(req, timeout=0):
        raise _http_error(429, {"X-RateLimit-Reset": "1700000000"})
    with pytest.raises(UpdateError, match="too many update checks"):
        check_for_update("0.1.0", fetch=fetch)


def test_certificate_problem_is_explained():
    import ssl
    def fetch(req, timeout=0):
        raise URLError(ssl.SSLCertVerificationError(1, "certificate verify failed"))
    with pytest.raises(UpdateError, match="certificate"):
        check_for_update("0.1.0", fetch=fetch)


def test_proxy_and_blocked_and_timeout_messages():
    for err, words in ((_http_error(407), "proxy"), (_http_error(403), "blocked"),
                       (URLError(TimeoutError()), "too long"), (TimeoutError(), "too long")):
        def fetch(req, timeout=0, err=err):
            raise err
        with pytest.raises(UpdateError, match=words):
            check_for_update("0.1.0", fetch=fetch)


def test_missing_download_file_is_explained():
    from labelkita.updates import download
    def fetch(req, timeout=0):
        raise _http_error(404)
    with pytest.raises(UpdateError, match="missing from the release"):
        download("https://example.invalid/data.zip", fetch=fetch)


@pytest.mark.parametrize("new,old,newer", [("v0.1.10", "0.1.9", True), ("v0.2.0", "0.1.1", True),
                                           ("v0.1.1", "0.1.1", False), ("v0.1.2-beta", "0.1.1", True),
                                           ("v0.1.0", "0.1.1", False)])
def test_version_compare(new, old, newer):
    from labelkita.updates import _ver
    assert (_ver(new) > _ver(old)) is newer


def test_about_dialog_checks_in_background_and_shows_errors(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita.gui.about_dialog import AboutDialog
    def fetch(req, timeout=0):
        raise _http_error(404)
    d = AboutDialog(PhraseTable.load(tmp_path / "x.csv", None), on_data_updated=lambda: None, fetch=fetch)
    qtbot.addWidget(d)
    d.update_button.click()
    qtbot.waitUntil(lambda: d.update_button.isEnabled(), timeout=5000)
    assert "Update check failed" in d.status.text() and "private" in d.status.text()
    assert d.status.property("kind") == "error"


def test_about_dialog_up_to_date(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    from labelkita import __version__
    from labelkita.gui.about_dialog import AboutDialog
    fetch = lambda r, timeout=0: FakeResp(json.dumps(release("v" + __version__)).encode())
    d = AboutDialog(PhraseTable.load(tmp_path / "x.csv", None), on_data_updated=lambda: None, fetch=fetch)
    qtbot.addWidget(d)
    d.check_updates()
    assert "latest version" in d.status.text() and not d.app_button.isVisible()
