"""Interactive a*-b* plot for the two inputs and calculated mixture."""
import pyqtgraph as pg
import numpy as np
import colour
from app.core.conversions import D50, D65, D65_10, SRGB


class LabPlot(pg.PlotWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setBackground("w")
        self.showGrid(x=True, y=True, alpha=0.25)
        self.setLabel("bottom", "a*", units="зелёный ← → красный")
        self.setLabel("left", "b*", units="синий ← → жёлтый")
        self.setTitle("CIE Lab — координаты a*–b*")
        self.addLegend()
        self.setMinimumHeight(280)
        self.setMouseEnabled(x=True, y=True)
        self.getViewBox().setAspectLocked(True, ratio=1)
        self.getViewBox().setDefaultPadding(0.15)
        self._wheel = pg.ImageItem(axisOrder="row-major")
        self.addItem(self._wheel)
        self._wheel.setZValue(-10)
        self._wheel_l = 65.0
        self._make_wheel("D50", "2")
        self._base_line = self.plot([], [], pen=pg.mkPen("#777777", width=1.5),
                                    name="Линия смешения")
        self._result_line = self.plot([], [], pen=pg.mkPen("#222222", width=2,
                                                           style=pg.QtCore.Qt.PenStyle.DashLine),
                                      name="Исходный → результат")
        self._points = pg.ScatterPlotItem(size=13, pen=pg.mkPen("k", width=1))
        self.addItem(self._points)

    def _make_wheel(self, illuminant="D50", observer="2"):
        # Illustrative constant-L* slice, clipped to sRGB; transparent outside the chroma disk.
        size, extent, lightness = 181, 125.0, self._wheel_l
        axis = np.linspace(-extent, extent, size)
        aa, bb = np.meshgrid(axis, axis)
        mask = aa*aa + bb*bb <= extent*extent
        labs = np.column_stack((np.full(mask.sum(), lightness), aa[mask], bb[mask]))
        white = D65_10 if (illuminant == "D65" and observer == "10") else (D65 if illuminant == "D65" else D50)
        xyz = colour.Lab_to_XYZ(labs, illuminant=white)
        if illuminant != "D65" or observer == "10":
            xyz = colour.adaptation.chromatic_adaptation(
                xyz, colour.xy_to_XYZ(white), colour.xy_to_XYZ(D65),
                method="Von Kries", transform="Bradford")
        linear = colour.XYZ_to_RGB(xyz, SRGB, apply_cctf_encoding=False)
        encoded = np.clip(SRGB.cctf_encoding(linear), 0, 1)
        image = np.zeros((size, size, 4), dtype=np.ubyte)
        image[mask, :3] = np.rint(encoded * 255).astype(np.ubyte)
        image[mask, 3] = 220
        self._wheel.setImage(image, autoLevels=False)
        self._wheel.setRect(pg.QtCore.QRectF(-extent, -extent, 2*extent, 2*extent))

    def set_conditions(self, illuminant="D50", observer="2"):
        if getattr(self, "_conditions", None) == (illuminant, observer):
            return
        self._conditions = (illuminant, observer)
        self._make_wheel(illuminant, observer)

    def update_colors(self, base, added, result):
        # Lab triples are (L*, a*, b*); plot horizontal a* and vertical b*.
        self._base_line.setData([base[1], added[1]], [base[2], added[2]])
        self._result_line.setData([base[1], result[1]], [base[2], result[2]])
        spots = [
            {"pos": (base[1], base[2]), "brush": pg.mkBrush("#3478c7"),
             "symbol": "o", "data": "Исходный"},
            {"pos": (added[1], added[2]), "brush": pg.mkBrush("#e58b2a"),
             "symbol": "s", "data": "Добавляемый"},
            {"pos": (result[1], result[2]), "brush": pg.mkBrush("#2a9d68"),
             "symbol": "star", "data": "Результат"},
        ]
        self._points.setData(spots)
        self.setToolTip(
            f"Исходный: a*={base[1]:.2f}, b*={base[2]:.2f}\n"
            f"Добавляемый: a*={added[1]:.2f}, b*={added[2]:.2f}\n"
            f"Результат: a*={result[1]:.2f}, b*={result[2]:.2f}"
        )
        xs = [base[1], added[1], result[1]]
        ys = [base[2], added[2], result[2]]
        xpad = max(5.0, (max(xs) - min(xs)) * 0.2)
        ypad = max(5.0, (max(ys) - min(ys)) * 0.2)
        radius = max(125.0, max(abs(v) for v in xs + ys) + 10.0)
        self.setXRange(-radius, radius, padding=0)
        self.setYRange(-radius, radius, padding=0)
