"""Interactive a*-b* plot for the two inputs and calculated mixture."""
import pyqtgraph as pg
import numpy as np
from app.core.colour_backend import colour
from app.core.conversions import D50, D65, D65_10, SRGB, lab_to_srgb


class LabPlot(pg.PlotWidget):
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setBackground("w")
        self.showGrid(x=True, y=True, alpha=0.25)
        self.setLabel("bottom", "−a* зелёный   ←   a*   →   +a* красный", color="#23354a")
        self.setLabel("left", "синий ← b* → жёлтый", color="#23354a")
        # Reserve matching gutters on opposite sides so (0, 0) is at the
        # centre of the entire widget, including the space used by the axes.
        metrics = self.fontMetrics()
        left = metrics.horizontalAdvance("−000") + metrics.height() + 18
        bottom = 2 * metrics.height() + 9
        self.getAxis("left").setWidth(left)
        self.getAxis("bottom").setHeight(bottom)
        self.getPlotItem().layout.setContentsMargins(8, bottom + 9, left + 8, 9)
        for axis in ("left", "bottom"):
            self.getAxis(axis).setTextPen("#34495e")
            self.getAxis(axis).setPen("#687e91")
        self.setMinimumHeight(210)
        self.setMouseEnabled(x=True, y=True)
        self.getViewBox().setAspectLocked(True, ratio=1)
        self._extent = 125.0
        self._conditions = None
        self.getViewBox().disableAutoRange()
        self.getViewBox().sigResized.connect(self.fit_view)
        self._wheel = pg.ImageItem(axisOrder="row-major")
        self.addItem(self._wheel)
        self._wheel.setZValue(-10)
        self._wheel_l = 65.0
        self._base_line = self.plot([], [], pen=pg.mkPen("#777777", width=1.5),
                                    name="Линия смешения")
        self._result_line = self.plot([], [], pen=pg.mkPen("#222222", width=2,
                                                           style=pg.QtCore.Qt.PenStyle.DashLine),
                                      name="Исходный → результат")
        self._points = pg.ScatterPlotItem(size=13, pen=pg.mkPen("k", width=1))
        self.addItem(self._points)

    def fit_view(self):
        view = self.getViewBox()
        side = min(view.width(), view.height())
        if side > 32:
            radius = self._extent * side / (side - 24)
            view.setRange(xRange=(-radius, radius), yRange=(-radius, radius), padding=0)

    def mouseDoubleClickEvent(self, event):
        self.fit_view()
        event.accept()

    def _make_wheel(self, illuminant="D50", observer="2"):
        # Illustrative constant-L* slice, clipped to sRGB; transparent outside the chroma disk.
        size, extent, lightness = 361, 125.0, self._wheel_l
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
        spots = []
        for coords, name, size in zip((base, added, result),
                                      ("Исходный", "Добавляемый", "Результат"), (15, 15, 10)):
            rgb = lab_to_srgb(coords, *(self._conditions or ("D65", "10")))["rgb"]
            spots.append(dict(pos=coords[1:], brush=pg.mkBrush(*rgb), symbol="o",
                              size=size, data=name, pen=pg.mkPen("#152534", width=1.5)))
        self._points.setData(spots)
        self.setToolTip(
            f"Исходный: a*={base[1]:.2f}, b*={base[2]:.2f}\n"
            f"Добавляемый: a*={added[1]:.2f}, b*={added[2]:.2f}\n"
            f"Результат: a*={result[1]:.2f}, b*={result[2]:.2f}"
        )
        extent = max(125.0, *(abs(x) for c in (base, added, result) for x in c[1:]))
        if extent != self._extent:
            self._extent = extent
            self.fit_view()
