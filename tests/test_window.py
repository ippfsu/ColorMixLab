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
        assert window.plot_3d is None
        window.tabs.setCurrentIndex(0)
        window.plot_tabs.setCurrentIndex(1)
        space = window.plot_3d
        assert space._conditions == ("D65", "10")
        window.plot_tabs.setCurrentIndex(0)
        window.conditions.setCurrentIndex(1)
        assert space._conditions == ("D65", "10")
        window.plot_tabs.setCurrentIndex(1)
        assert window.plot_3d is space
        assert space._conditions == ("D50", "2")
        window.plot_tabs.setCurrentIndex(0)
        window.conditions.setCurrentIndex(0)
        for n in (2, 1, 0):
            window.color_library = window.color_library[:n]
            window._refresh_library_cache()
            window.proportion_slider.setValue(n * 100)
            assert not window.nearest_swatches[n].color_panel.styleSheet()
    finally:
        window.close()
        app.processEvents()


def test_startup_warning_scope():
    import subprocess
    import sys
    from pathlib import Path
    result = subprocess.run(
        [sys.executable, "-B", "-c",
         "import main, sys, warnings; assert 'pyqtgraph.opengl' not in sys.modules; "
         "warnings.warn('other warning')"],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, check=True,
    )
    assert b"Matplotlib" not in result.stderr
    assert b"other warning" in result.stderr


def test_library_add_filter_and_import(tmp_path, monkeypatch):
    from app.ui import color_library_dialog as ui
    app = QApplication.instance() or QApplication([])
    first = dict(name="Охра", code="01", L=65, a=10, b=40, condition="D65/10")
    other = dict(first, name="Слива", code="02", condition="D50/2")
    dialog = ui.ColorLibraryDialog([first], (65, 10, 40), (45, -5, 6))
    dialog.resize(700, 420)
    dialog.show()
    app.processEvents()
    assert dialog.selected() == first
    dialog.search.setText("нет такого")
    assert not dialog.base.isEnabled() and dialog.selected() is None
    form = ui.AddColor(dialog)
    form.name.setText(first["name"])
    form.code.setText(first["code"])
    assert not form.save.isEnabled()
    form.name.setText("Новый")
    form.source.setCurrentIndex(1)
    assert ui.lab(form.record()) == (45, -5, 6)
    form.source.setCurrentIndex(2)
    form.fields[1].setValue(-12.5)
    assert form.record()["a"] == -12.5
    assert form.save.isEnabled()
    dialog.append([form.record()])
    assert dialog.selected()["name"] == "Новый"
    assert not dialog.search.text()

    path = tmp_path / "import.csv"
    ui.save_csv(path, [first, other, other])
    monkeypatch.setattr(ui.QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))
    monkeypatch.setattr(ui.ImportReview, "exec", lambda self: self.reject())
    dialog.import_file()
    assert len(dialog.colors) == 2

    def confirm(review):
        assert review.new == [other]
        return ui.QDialog.Accepted

    monkeypatch.setattr(ui.ImportReview, "exec", confirm)
    dialog.import_file()
    assert len(dialog.colors) == 3 and dialog.selected() == other
    assert not dialog.base.isEnabled()
    assert not ui.ImportReview(dialog, path, [other]).confirm.isEnabled()
    dialog.search.setText("Охра")
    dialog.added.click()
    assert dialog.selected_color == ("added", (65, 10, 40))
    dialog.close()


def test_plot_framing():
    from PySide6.QtGui import QVector3D
    from app.ui.lab_plot import LabPlot
    from app.ui.lab_3d_plot import Lab3DPlot

    app = QApplication.instance() or QApplication([])
    plot = LabPlot()
    plot.set_conditions("D65", "10")
    plot.show()
    try:
        for width, height in ((800, 300), (320, 620), (500, 500)):
            plot.resize(width, height)
            app.processEvents()
            plot.update_colors((40, -20, 15), (90, 30, 12), (65, 5, 13.5))
            for low, high in plot.getViewBox().viewRange():
                assert low < -125 and high > 125
                assert abs(low + high) < 1e-5
            assert all(p.symbol() == "o" for p in plot._points.points())
    finally:
        plot.close()

    space = Lab3DPlot()
    center = QVector3D(0, 0, 0)
    assert space.opts["elevation"] == 22
    assert space.opts["azimuth"] == 35
    for angle in (0, 45, 120, 180):
        space.orbit(angle, 10)
        assert space.opts["center"] == center
        matrix = space.projectionMatrix() * space.viewMatrix()
        assert matrix.map(center).toVector2D().length() < 1e-5
        for point in (QVector3D(115, 0, 0), QVector3D(0, -115, 0), QVector3D(0, 0, 100)):
            projected = matrix.map(point)
            assert max(abs(projected.x()), abs(projected.y())) < 1
    space.close()


def test_visible_plot_center_and_bottom_axis(tmp_path, monkeypatch):
    from PySide6.QtCore import QPointF
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(main_window, "library_path", lambda: tmp_path / "colors.json")
    window = main_window.MainWindow()
    window.show()
    try:
        plot = window.plot
        for size in ((1120, 760), (1366, 680), (800, 560), (1500, 930)):
            window.resize(*size)
            app.processEvents()
            app.processEvents()
            center = plot.getViewBox().mapViewToScene(QPointF())
            assert abs(center.x() - plot.width() / 2) < 1
            assert abs(center.y() - plot.height() / 2) < 1
            axis = plot.getAxis("bottom")
            assert "a*" in axis.label.toPlainText()
            assert plot.sceneRect().contains(axis.label.sceneBoundingRect())
            assert plot.viewport().visibleRegion().boundingRect() == plot.viewport().rect()
    finally:
        window.close()
