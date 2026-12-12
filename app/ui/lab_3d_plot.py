"""Interactive 3D CIE Lab plot using pyqtgraph.opengl."""
from __future__ import annotations
 
import numpy as np
import pyqtgraph.opengl as gl
 
from app.core.conversions import encoded_srgb, lab_to_srgb
 
 
class Lab3DPlot(gl.GLViewWidget):
    """Plots Lab coordinates as (a*, b*, L*) with interactive rotation/zoom."""
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setMinimumHeight(280)
        self.setBackgroundColor((250, 250, 250, 255))
        self.setCameraPosition(distance=210, elevation=22, azimuth=35)
        grid = gl.GLGridItem()
        grid.setSize(160, 160, 160)
        grid.setSpacing(20, 20, 20)
        grid.translate(0, 0, 0)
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
        self._axis_labels = []
        for pos, text, color in [((82, 0, 0), "+a* красный", (0.75, 0.1, 0.1, 1)), ((-82, 0, 0), "−a* зелёный", (0.1, 0.5, 0.15, 1)), ((0, 82, 0), "+b* жёлтый", (0.65, 0.5, 0.05, 1)), ((0, -82, 0), "−b* синий", (0.1, 0.25, 0.75, 1))]:
            label = gl.GLTextItem(pos=pos, text=text, color=color)
            self.addItem(label)
            self._axis_labels.append(label)
        self._mix_line = gl.GLLinePlotItem(pos=np.zeros((2, 3)), color=(0.2, 0.2, 0.2, 1), width=2, antialias=True)
        self._path_line = gl.GLLinePlotItem(pos=np.zeros((2, 3)), color=(0.4, 0.4, 0.4, 0.7), width=1, antialias=True)
        self.addItem(self._path_line)
        self.addItem(self._mix_line)
        # Use one scatter item per colour. This avoids per-vertex colour-array
        # issues seen with some pyqtgraph/OpenGL driver combinations.
        self._scatters = []
        for size in (16, 16, 20):
            scatter = gl.GLScatterPlotItem(
                pos=np.zeros((1, 3), dtype=np.float32),
                color=(0.15, 0.15, 0.15, 1.0),
                size=size,
                pxMode=True,
                # GLScatterPlotItem defaults to 'additive' blending, which adds the
                # point colour to the (light) background and saturates to white,
                # making the points invisible. Use normal alpha blending instead.
                glOptions="translucent",
            )
            self.addItem(scatter)
            self._scatters.append(scatter)
        self.setToolTip("3D CIE Lab: X=a*, Y=b*, Z=L*. Перетаскивайте мышью для вращения; колесо — масштаб.")
 
    @staticmethod
    def _rgb(lab, illuminant="D50", observer="2"):
        result = lab_to_srgb(lab, illuminant, observer)
        return tuple(channel / 255.0 for channel in result["rgb"])
 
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
        for scatter, point, lab in zip(self._scatters, points, (base, added, result)):
            rgb = self._rgb(lab, illuminant, observer)
            # Keep coordinates and colours as explicit float32 values for GL.
            scatter.setData(
                pos=np.asarray([point], dtype=np.float32),
                color=(*rgb, 1.0),
            )