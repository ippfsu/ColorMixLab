"""Offscreen checks for window controls, independent of the user's library."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLineEdit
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

        tab = window.proportions
        window.tabs.setCurrentWidget(tab)

        def select_first():
            dialog = app.activeModalWidget()
            dialog.findChild(QLineEdit).setText("6001 U")
            dialog.accept()

        for row in (tab.target, tab.rows[0]):
            QTimer.singleShot(0, select_first)
            row.choose.click()
            assert row.name.text() == "6001 U"
            assert row.lab() == (83.69, -1.27, 42.54)
        tab.calculate.click()
        assert tab.rows[0].share.text() == "100.0 %"
        assert tab.result.text().endswith("0.00")
        window.conditions.setCurrentIndex(1)
        assert not tab.calculate.isEnabled()
        window.conditions.setCurrentIndex(0)
        assert tab.calculate.isEnabled()
        tab.rows[1].fields[1].setValue(12)
        assert tab.rows[0].share.text() == "—"
        for _ in range(9):
            tab.add.click()
        assert len(tab.rows) == 10 and not tab.add.isEnabled()
        tab.calculate.click()
        assert tab.rows[0].name.text() == "6001 U"
        tab.rows[-1].remove.click()
        assert len(tab.rows) == 9 and tab.add.isEnabled()
        assert window.proportion_spin.value() == 10
        for n in (2, 1, 0):
            window.color_library = window.color_library[:n]
            window._refresh_library_cache()
            window.proportion_slider.setValue(n * 100)
            assert not window.nearest_swatches[n].color_panel.styleSheet()
    finally:
        window.close()
        app.processEvents()
