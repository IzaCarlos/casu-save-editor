import os
import tempfile
import pytest
from PyQt6.QtWidgets import QApplication

from core import save_sv
from gui.main_window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_main_window_load_and_heal(qapp, sample_save_data):
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "save.sv")
        save_sv(sample_save_data, path, backup=False)

        win = MainWindow()
        win.load_file(path)

        assert win.data is not None
        assert win.data["biome"] == 3
        assert win.btn_save.isEnabled() is True

        # test quick heal
        win._on_quick_heal()
        assert win.data["body"]["bloodOxygen"] == 100.0
        assert win.data["limbs"][0]["broken"] is False

        # test tab switching sync
        win.tabs.setCurrentIndex(3)  # Raw JSON
        win.tabs.setCurrentIndex(0)  # Back to Overview
        assert win.data["body"]["bloodOxygen"] == 100.0
