"""Interactive 3D CIE Lab plot using pyqtgraph.opengl."""
from __future__ import annotations
 
import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QVector3D, QVector4D
import pyqtgraph.opengl as gl
 
from app.core.conversions import encoded_srgb, lab_to_srgb
 
 
class Lab3DPlot(gl.GLViewWidget):
    """Plots Lab coordinates as (a*, b*, L*) with interactive rotation/zoom."""
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setMinimumHeight(280)
        surface = self.format()
        surface.setSamples(4)
        self.setFormat(surface)
        self.setBackgroundColor((250, 250, 250, 255))
        self._radius = 126.0
        self._markers = []
        self.reset_view()
        grid = gl.GLGridItem()
        grid.setSize(160, 160, 160)
        grid.setSpacing(20, 20, 20)
        grid.translate(0, 0, 0.3)
        self.addItem(grid)
        self._axes = []
        for start, end, color in (
            ((-80, 0, 0), (80, 0, 0), (0.75, 0.15, 0.15, 1)),
            ((0, -80, 0), (0, 80, 0), (0.15, 0.55, 0.2, 1)),
            ((0, 0, 0), (0, 0, 100), (0.15, 0.3, 0.8, 1)),
        ):
            line = gl.GLLinePlotItem(pos=np.array([start, end]), color=color, width=2, antialias=True)
            self.addItem(line)
            self._axes.append(line)
        self._wheel_items = []
        # Axis-end labels: +a* red, -a* green, +b* yellow, -b* blue.
        self._axis_labels = [
            (QVector4D(119, 0, 0, 1), "+a* красный"),
            (QVector4D(-119, 0, 0, 1), "−a* зелёный"),
            (QVector4D(0, 119, 0, 1), "+b* жёлтый"),
            (QVector4D(0, -119, 0, 1), "−b* синий"),
        ]
        self._mix_line = gl.GLLinePlotItem(pos=np.zeros((2, 3)), color=(0.2, 0.2, 0.2, 1), width=2, antialias=True)
        self._path_line = gl.GLLinePlotItem(pos=np.zeros((2, 3)), color=(0.4, 0.4, 0.4, 0.7), width=1, antialias=True)
        self.addItem(self._path_line)
        self.addItem(self._mix_line)
        self.setToolTip("Перетаскивание — вращение, колесо — масштаб, двойной щелчок — вернуть вид.")

    def fit_distance(self):
        # GLViewWidget specifies horizontal FOV. Fit a bounding sphere on both axes.
        slope = np.tan(np.radians(self.opts["fov"] / 2))
        slope *= min(1.0, max(1, self.height()) / max(1, self.width()))
        return self._radius * 1.08 * np.hypot(1, 1 / slope)

    def reset_view(self):
        self.opts["fov"] = 60
        self._fit_distance = self.fit_distance()
        self.setCameraPosition(pos=QVector3D(0, 0, 50), distance=self._fit_distance,
                               elevation=25, azimuth=35)

    def mouseDoubleClickEvent(self, event):
        self.reset_view()
        event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refit()

    def _refit(self):
        zoom = self.opts["distance"] / self._fit_distance
        self._fit_distance = self.fit_distance()
        self.setCameraPosition(distance=self._fit_distance * zoom)

    def paintGL(self, region=None, viewport=None, useItemNames=False):
        super().paintGL(region, viewport, useItemNames)
        if useItemNames or not self._markers:
            return
        # Paint circles in logical pixels after the GL pass, without point sprites.
        transform = self.projectionMatrix(region) * self.viewMatrix()

        def project(point):
            clip = transform.map(point)
            if clip.w() <= 0 or abs(clip.z()) > clip.w():
                return None
            return QPointF((1 + clip.x() / clip.w()) * self.width() / 2,
                           (1 - clip.y() / clip.w()) * self.height() / 2)

        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QColor("#213447"))
            for point, text in self._axis_labels:
                pos = project(point)
                if pos is None:
                    continue
                width = painter.fontMetrics().horizontalAdvance(text)
                x = pos.x() + 4 if pos.x() >= self.width() / 2 else pos.x() - width - 4
                box = painter.fontMetrics().boundingRect(text)
                box.moveCenter(QPointF(x + width / 2, pos.y()).toPoint())
                painter.fillRect(box.adjusted(-2, -1, 2, 1), QColor(250, 250, 250, 215))
                painter.drawText(box, Qt.AlignCenter, text)
            painter.setPen(QPen(QColor("#152534"), 1.5))
            for point, color, radius in self._markers:
                pos = project(point)
                if pos is None:
                    continue
                painter.setBrush(color)
                painter.drawEllipse(pos, radius, radius)
        finally:
            painter.end()

    def _make_wheel(self, illuminant="D50", observer="2"):
        for item in self._wheel_items:
            self.removeItem(item)
        self._wheel_items.clear()
        # Filled disk at L*=0, coloured from the constant-L*=50 Lab slice.
        # Use a triangle fan mesh rather than hundreds of separate line objects.
        segments = 180
        radius = 115.0
        angles = np.linspace(0, 2*np.pi, segments, endpoint=False)
        vertices = np.zeros((segments + 1, 3))
        vertices[1:, 0] = radius * np.cos(angles)
        vertices[1:, 1] = radius * np.sin(angles)
        labs = np.column_stack((np.full(segments + 1, 50.0), vertices[:, :2]))
        rgb = encoded_srgb(labs, illuminant, observer)
        colors = np.full((segments + 1, 4), 0.92)
        colors[:, :3] = np.rint(np.clip(rgb, 0, 1) * 255) / 255
        faces = [[0, i+1, ((i+1) % segments)+1] for i in range(segments)]
        meshdata = gl.MeshData(vertexes=np.asarray(vertices, dtype=np.float32),
                               faces=np.asarray(faces, dtype=np.uint32),
                               vertexColors=np.asarray(colors, dtype=np.float32))
        wheel = gl.GLMeshItem(meshdata=meshdata, smooth=False, drawFaces=True,
                              drawEdges=False, glOptions="translucent")
        wheel.setGLOptions("translucent")
        self.addItem(wheel)
        self._wheel_items.append(wheel)

    def set_conditions(self, illuminant="D50", observer="2"):
        if getattr(self, "_conditions", None) == (illuminant, observer):
            return
        self._conditions = (illuminant, observer)
        self._make_wheel(illuminant, observer)

    def update_colors(self, base, added, result, illuminant="D50", observer="2"):
        # GL axes: X=a*, Y=b*, Z=L*.
        points = np.array([[c[1], c[2], c[0]] for c in (base, added, result)], dtype=float)
        self._path_line.setData(pos=points[[0, 1]])
        self._mix_line.setData(pos=points[[0, 2]])
        radius = max(126.0, np.linalg.norm(points - [0, 0, 50], axis=1).max())
        if radius != self._radius:
            self._radius = radius
            self._refit()
        self._markers = [
            (QVector4D(*point, 1), QColor(*lab_to_srgb(lab, illuminant, observer)["rgb"]), size)
            for point, lab, size in zip(points, (base, added, result), (8, 8, 5))
        ]
        self.update()
