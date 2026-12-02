from labelkita import app
from labelkita.phrases import MASTER_PATH


def test_build_window_uses_shipped_table_and_user_dir(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    w = app.build_window()
    qtbot.addWidget(w)
    assert app.master_table_path() == MASTER_PATH
    assert w.table.lookup("unit", "biji") is not None


def test_updated_table_in_user_dir_takes_over(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("LABELKITA_HOME", str(tmp_path))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "phrases.csv").write_text("kind,key,zh,ta,sem,plain_ms,pictograms,added_by,verified_by\n")
    assert app.master_table_path() == tmp_path / "data" / "phrases.csv"
