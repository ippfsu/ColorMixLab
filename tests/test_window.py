"""Offscreen checks for window controls, independent of the user's library."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox
from app.ui import main_window


def test_conditions_and_target(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(main_window, "library_path", lambda: tmp_path / "colors.json")
    window = main_window.MainWindow()
    try:
        assert window.proportion_slider.value() == window.proportion_spin.value() * 10 == 100
        assert window.conditions.currentData() == ("D65", "10")
        assert len(window._candidates) == 2390
        window.conditions.setCurrentIndex(1)
        assert window.conditions.currentData() == ("D50", "2")
        assert not window._candidates
        window.conditions.setCurrentIndex(0)
        assert len(window._candidates) == 2390
        assert all(c["condition"] == "D65/10" for c in window._candidates)

        def select_target(dialog):
            dialog.selected_color = ("target", dialog.current_added)

        monkeypatch.setattr(main_window.ColorLibraryDialog, "exec", select_target)
        monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
        window.open_color_library()
        assert window.proportion_spin.value() == 100
        assert window.proportion_slider.value() == 1000
        for n in (2, 1, 0):
            window.color_library = window.color_library[:n]
            window._refresh_library_cache()
            window.proportion_slider.setValue(n * 100)
            assert not window.nearest_swatches[n].color_panel.styleSheet()
    finally:
        window.close()
        app.processEvents()
