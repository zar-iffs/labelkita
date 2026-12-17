import io
import json
from pathlib import Path

from labelkita import updates as old
from labelkita2 import updates

ROOT = Path(__file__).resolve().parents[1]


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _fetch(releases):
    def fetch(req, timeout=20):
        return _Resp(json.dumps(releases).encode())
    return fetch


def _rel(tag, asset, **kw):
    return {"tag_name": tag, "assets": [{"name": asset, "browser_download_url": f"https://x/{asset}"}], **kw}


RELS = [_rel("v0.1.10", "labelkita-0.1.10-windows.zip"), _rel("v2.0.1", "labelkita2-2.0.1-windows.zip"),
        _rel("v2.0.2", "labelkita2-2.0.2-windows.zip"), _rel("v2.0.3", "labelkita2-2.0.3-windows.zip", draft=True)]


def test_picks_the_newest_published_2_release():
    info = updates.latest_v2(_fetch(RELS))
    assert info.version == "2.0.2" and info.app_zip_url.endswith("labelkita2-2.0.2-windows.zip")


def test_none_when_only_0_1_releases_exist():
    assert updates.latest_v2(_fetch(RELS[:1])) is None
    assert updates.check("2.0.0", _fetch(RELS[:1])) is None


def test_check_only_offers_newer():
    assert updates.check("2.0.2", _fetch(RELS)) is None
    assert updates.check("2.0.0", _fetch(RELS)).version == "2.0.2"


def test_the_0_1_app_never_takes_a_2_0_download():
    assert not old.APP_ASSET.match("labelkita2-2.0.0-windows.zip")
    assert updates.APP_ASSET.match("labelkita2-2.0.0-windows.zip")
    assert not updates.APP_ASSET.match("labelkita-0.1.10-windows.zip")


def test_2_0_releases_are_never_marked_latest_and_never_automatic():
    wf = (ROOT / ".github" / "workflows" / "release2.yml").read_text()
    assert "make_latest: false" in wf
    on = wf.split("\non:", 1)[1].split("\njobs:", 1)[0]
    assert "push:" not in on and "workflow_dispatch" in on


def test_the_0_1_release_workflow_skips_2_0_tags():
    wf = (ROOT / ".github" / "workflows" / "release.yml").read_text()
    assert "startsWith(github.event.release.tag_name, 'v2.')" in wf
