"""No text may be cut off anywhere in LabelKita 2.0, on 1280x720 to 1920x1080 screens at 100-200%."""
import subprocess
import sys
from pathlib import Path

import pytest

from labelkita.gui import fitcheck
from labelkita2.gui import style

ROOT = Path(__file__).resolve().parents[1]
SCREENS = ["1280x720", "1366x768", "1600x900", "1920x1080"]
SCALES = ["1", "1.25", "1.5", "1.75", "2"]


@pytest.mark.parametrize("skin", ["glass", "dark"])
def test_no_state_in_the_2_0_stylesheet_changes_text_size(skin):
    assert fitcheck.stylesheet_state_problems(style.stylesheet(skin)) == []


@pytest.mark.parametrize("scale", SCALES)
@pytest.mark.parametrize("screen", SCREENS)
def test_every_2_0_window_and_dialog_fits(screen, scale):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_ui_fit_2.py"), "--screen", screen,
                        "--scale", scale], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, "Text is cut off:\n" + r.stdout[-6000:] + r.stderr[-2000:]
