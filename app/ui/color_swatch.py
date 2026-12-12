"""Reusable color swatch widget."""
from PySide6.QtWidgets import QSizePolicy, QFrame, QLabel, QVBoxLayout
from PySide6.QtCore import Qt


class ColorSwatch(QFrame):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.title_label = QLabel(title)
        self.title_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setStyleSheet("font-weight: 600")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.color_panel = QFrame()
        self.color_panel.setMinimumHeight(54)
        self.color_panel.setFrameShape(QFrame.Shape.Box)
        self.value_label = QLabel("Lab —")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rgb_label = QLabel("RGB —")
        self.rgb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hex_label = QLabel("HEX —")
        self.hex_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cmyk_label = QLabel("CMYK —")
        self.cmyk_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(7, 6, 7, 6)
        layout.setSpacing(3)
        layout.addWidget(self.title_label)
        layout.addWidget(self.color_panel)
        layout.addWidget(self.value_label)
        layout.addWidget(self.rgb_label)
        layout.addWidget(self.cmyk_label)
        layout.addWidget(self.hex_label)

    def set_color(self, lab, display: dict, cmyk=None):
        r, g, b = display["rgb"]
        self.color_panel.setStyleSheet(
            f"background-color: rgb({r}, {g}, {b}); border-radius: 5px;"
        )
        self.value_label.setText(
            f"L* {lab[0]:.2f}   a* {lab[1]:.2f}   b* {lab[2]:.2f}"
        )
        self.rgb_label.setText(f"RGB {r}, {g}, {b}")
        self.hex_label.setText(display["hex"])
        if cmyk is None:
            self.cmyk_label.setText("CMYK —")
        else:
            self.cmyk_label.setText("CMYK " + "/".join(str(v) for v in cmyk) + "%")
