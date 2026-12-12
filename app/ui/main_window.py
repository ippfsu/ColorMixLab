"""Main ColorMix Lab window: manual Lab input, mix controls and a*-b* plot."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QDoubleSpinBox, QSlider, QSpinBox, QMessageBox,
    QFrame, QScrollArea, QTabWidget, QComboBox
)

from app.core.conversions import lab_to_srgb, rgb_to_cmyk
from app.core.mixing import mix_lab
from app.core.delta_e import delta_e_2000
from app.core.color_analysis import analyze_change
from app.ui.color_swatch import ColorSwatch
from app.ui.lab_plot import LabPlot
from app.ui.theme import STYLE
from app.ui.proportions import ProportionsTab
from app.ui.color_library_dialog import ColorLibraryDialog
from app.core.color_library import library_path, open_library, save_json
import numpy as np
from app.core.colour_backend import colour


class LabInput(QGroupBox):
    """Three editable Lab coordinates."""
    def __init__(self, title: str, values, parent=None):
        super().__init__(title, parent)
        layout = QGridLayout(self)
        self.fields = []
        for row, (name, value, low, high) in enumerate((
            ("L*", values[0], 0.0, 100.0),
            ("a*", values[1], -160.0, 160.0),
            ("b*", values[2], -160.0, 160.0),
        )):
            layout.addWidget(QLabel(name), row, 0)
            spin = QDoubleSpinBox()
            spin.setRange(low, high)
            spin.setDecimals(2)
            spin.setSingleStep(0.5)
            spin.setKeyboardTracking(False)
            spin.setValue(value)
            spin.setMinimumWidth(105)
            layout.addWidget(spin, row, 1)
            self.fields.append(spin)

    def value(self):
        return tuple(field.value() for field in self.fields)

    def connect_changed(self, callback):
        for field in self.fields:
            field.valueChanged.connect(callback)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(STYLE)
        self.setWindowTitle("ColorMix Lab")
        self.resize(1120, 760)
        self.setMinimumSize(780, 530)

        # Example values are explicitly generic working examples, not Pantone data.
        self.conditions = QComboBox()
        self.conditions.addItem("D65 / 10° (по умолчанию)", ("D65", "10"))
        self.conditions.addItem("D50 / 2°", ("D50", "2"))
        self.base_input = LabInput("Исходный цвет · Lab", (48.2, 32.0, 18.0))
        self.added_input = LabInput("Добавляемый цвет · Lab", (65.0, -18.0, 42.0))
        self.base_swatch = ColorSwatch("Исходный")
        self.added_swatch = ColorSwatch("Добавляемый")
        self.result_swatch = ColorSwatch("Результат")
        self.nearest_swatches = [ColorSwatch(f"Ближайший {i}") for i in range(1, 4)]
        self._library_lab = np.empty((0, 3), dtype=float)

        self.proportion_slider = QSlider(Qt.Orientation.Horizontal)
        self.proportion_slider.setRange(0, 1000)  # 0.0–100.0%, 0.1% increments
        self.proportion_slider.setSingleStep(1)
        self.proportion_slider.setPageStep(10)
        self.proportion_spin = QDoubleSpinBox()
        self.proportion_spin.setRange(0.0, 100.0)
        self.proportion_spin.setDecimals(1)
        self.proportion_spin.setSuffix(" %")
        self.proportion_spin.setSingleStep(0.1)
        self.proportion_spin.setValue(10.0)
        self.proportion_slider.setValue(round(self.proportion_spin.value() * 10))
        self.proportion_spin.setKeyboardTracking(False)
        self.mix_warning = QLabel(
            "Линейная оценка Lab. Для печати нужна пробная выкраска."
        )
        self.mix_warning.setWordWrap(True)
        self.mix_warning.setStyleSheet("color: #555;")
        self.delta_label = QLabel("ΔL* —   Δa* —   Δb* —")
        self.delta_e_label = QLabel("ΔE00 —")
        self.chroma_label = QLabel("C*ab —")
        self.hue_label = QLabel("h°ab —")
        self.gamut_label = QLabel("")
        self.nearest_label = QLabel("3 ближайших цвета библиотеки: —")
        self.nearest_label.setTextFormat(Qt.PlainText)
        self.nearest_label.setWordWrap(True)
        self.gamut_label.setWordWrap(True)
        self.gamut_label.setStyleSheet("color: #9b4b00;")
        self.plot = LabPlot()
        self.plot_3d = None
        self._space_layout = QVBoxLayout()
        self._space_layout.setContentsMargins(0, 0, 0, 0)
        space = QWidget()
        space.setLayout(self._space_layout)
        self.plot_tabs = QTabWidget()
        self.plot_tabs.addTab(self.plot, "Плоскость a*–b*")
        self.plot_tabs.addTab(space, "Пространство 3D Lab")
        self.library_path = library_path()
        try:
            self.color_library = open_library(self.library_path)
        except ValueError as exc:
            self.color_library = []
            QMessageBox.critical(self, "Библиотека недоступна",
                                 f"{self.library_path}\n{exc}\nИсправьте файл и перезапустите программу.")
            self.library_path = None

        root = QWidget()
        root.setObjectName("page")
        outer = QVBoxLayout(root)
        header = QHBoxLayout()
        title = QLabel("ColorMix Lab")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        subtitle = QLabel("Приблизительное смешение в CIE Lab")
        subtitle.setStyleSheet("color: #666;")
        header.addWidget(title)
        header.addSpacing(12)
        self.subtitle = subtitle
        header.addWidget(subtitle)
        header.addStretch()
        library_button = QPushButton("Библиотека цветов…")
        library_button.setObjectName("primary")
        library_button.setEnabled(self.library_path is not None)
        library_button.clicked.connect(self.open_color_library)
        header.addWidget(library_button)
        header.addWidget(QLabel("Условия:"))
        header.addWidget(self.conditions)
        outer.addLayout(header)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        mixing = QWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(mixing)
        mixing.setObjectName("page")
        scroll.setStyleSheet("QScrollArea {border: none}")
        page = QWidget()
        page.setObjectName("page")
        split = QVBoxLayout(page)
        split.setContentsMargins(0, 0, 0, 0)
        self.controls_scroll = scroll
        split.addWidget(scroll, 3)
        self.tabs.addTab(page, "Смешение")
        self.proportions = ProportionsTab(self.conditions, lambda: self._candidates)
        self.tabs.addTab(self.proportions, "Подбор пропорций")
        self.tabs.currentChanged.connect(lambda index: library_button.setVisible(index == 0))
        outer = QVBoxLayout(mixing)
        outer.setContentsMargins(0, 0, 0, 0)

        inputs_row = QHBoxLayout()
        inputs_row.addWidget(self.base_input, 1)
        inputs_row.addWidget(self.added_input, 1)
        controls = QGroupBox("Доля добавления")
        control_layout = QVBoxLayout(controls)
        control_layout.addWidget(self.proportion_slider)
        exact_row = QHBoxLayout()
        exact_row.addWidget(QLabel("Доля от 0 до 100 %"))
        exact_row.addWidget(self.proportion_spin)
        control_layout.addLayout(exact_row)
        control_layout.addWidget(self.mix_warning)
        inputs_row.addWidget(controls, 2)
        outer.addLayout(inputs_row)

        self.swatch_groups = QHBoxLayout()
        swatches = QHBoxLayout()
        self.swatch_groups.addLayout(swatches, 1)
        swatches.addWidget(self.base_swatch)
        swatches.addWidget(self.added_swatch)
        swatches.addWidget(self.result_swatch)
        nearest_box = QGroupBox("Ближайшие цвета библиотеки")
        nearest_layout = QHBoxLayout(nearest_box)
        nearest_layout.setContentsMargins(4, 8, 4, 4)
        nearest_layout.setSpacing(4)
        for swatch in self.nearest_swatches:
            swatch.setMinimumWidth(112)
            nearest_layout.addWidget(swatch)
        self.swatch_groups.addWidget(nearest_box, 1)
        outer.addLayout(self.swatch_groups)

        lower = QHBoxLayout()
        lower.addWidget(self.plot_tabs, 3)
        results_box = QGroupBox("Изменение относительно исходного цвета")
        results_layout = QVBoxLayout(results_box)
        self.delta_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.delta_e_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #086c62")
        self.delta_label.setWordWrap(True)
        self.delta_e_label.setWordWrap(True)
        results_layout.addWidget(self.delta_label)
        results_layout.addWidget(self.delta_e_label)
        results_layout.addWidget(self.chroma_label)
        results_layout.addWidget(self.hue_label)
        cmyk_note = QLabel("CMYK рассчитан из sRGB без ICC-профиля.")
        cmyk_note.setWordWrap(True)
        cmyk_note.setStyleSheet("color: #666; font-size: 11px;")
        results_layout.addWidget(cmyk_note)
        results_layout.addWidget(self.gamut_label)
        results_layout.addWidget(self.nearest_label)
        results_layout.setSpacing(5)
        copy_hex = QPushButton("Копировать HEX")
        copy_rgb = QPushButton("Копировать RGB")
        copy_hex.clicked.connect(self.copy_hex)
        copy_rgb.clicked.connect(self.copy_rgb)
        copy_actions = QHBoxLayout()
        copy_actions.addWidget(copy_hex)
        copy_actions.addWidget(copy_rgb)
        results_layout.addLayout(copy_actions)
        results_layout.addStretch()
        results_scroll = QScrollArea()
        results_scroll.setWidgetResizable(True)
        results_scroll.setWidget(results_box)
        results_scroll.setStyleSheet("QScrollArea {border: none}")
        lower.addWidget(results_scroll, 2)
        split.addLayout(lower, 2)

        self.setCentralWidget(root)
        self.plot_tabs.ensurePolished()
        self.plot_tabs.setMinimumHeight(self.plot_tabs.minimumSizeHint().height() + 6)
        self.plot_tabs.currentChanged.connect(self.recalculate)
        self.base_input.connect_changed(self.recalculate)
        self.added_input.connect_changed(self.recalculate)
        self.conditions.currentIndexChanged.connect(self._refresh_library_cache)
        self.conditions.currentIndexChanged.connect(self.recalculate)
        self.proportion_slider.valueChanged.connect(self._slider_changed)
        self.proportion_spin.valueChanged.connect(self._spin_changed)
        self._last_result_display = None
        self._refresh_library_cache()
        self.recalculate()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "swatch_groups"):
            self.subtitle.setVisible(self.width() >= 930)
            self._arrange_swatches()

    def _arrange_swatches(self):
        layout = self.swatch_groups
        required = sum(layout.itemAt(i).minimumSize().width() for i in range(2))
        direction = QHBoxLayout.Direction
        layout.setDirection(direction.TopToBottom if self.width() < required + 46
                            else direction.LeftToRight)
        controls = self.controls_scroll.widget()
        controls.layout().invalidate()
        self.controls_scroll.setMaximumHeight(controls.layout().sizeHint().height() + 2)

    def _slider_changed(self, value: int):
        self.proportion_spin.blockSignals(True)
        self.proportion_spin.setValue(value / 10.0)
        self.proportion_spin.blockSignals(False)
        self.recalculate()

    def _spin_changed(self, value: float):
        self.proportion_slider.blockSignals(True)
        self.proportion_slider.setValue(round(value * 10))
        self.proportion_slider.blockSignals(False)
        self.recalculate()

    def recalculate(self, *_):
        try:
            base = self.base_input.value()
            added = self.added_input.value()
            p = self.proportion_spin.value() / 100.0
            result = mix_lab(base, added, p)
            illuminant, observer = self.conditions.currentData()
            base_display = lab_to_srgb(base, illuminant, observer)
            added_display = lab_to_srgb(added, illuminant, observer)
            result_display = lab_to_srgb(result, illuminant, observer)
            analysis = analyze_change(base, result)
            delta = (analysis["delta_L"], analysis["delta_a"], analysis["delta_b"])
            de = delta_e_2000(base, result)

            cmyk_base = rgb_to_cmyk(base_display["rgb"], scale=255)
            cmyk_added = rgb_to_cmyk(added_display["rgb"], scale=255)
            cmyk_result = rgb_to_cmyk(result_display["rgb"], scale=255)
            self.base_swatch.set_color(base, base_display, cmyk_base)
            self.added_swatch.set_color(added, added_display, cmyk_added)
            self.result_swatch.set_color(result, result_display, cmyk_result)
            self.delta_label.setText(
                f"ΔL* {delta[0]:+.2f}   Δa* {delta[1]:+.2f}   Δb* {delta[2]:+.2f}"
            )
            self.delta_e_label.setText(f"ΔE00  {de:.3f}  ·  {self._delta_e_interpretation(de)}")
            self.chroma_label.setText(
                f"C*ab  {analysis['chroma_reference']:.2f} → {analysis['chroma_sample']:.2f}  "
                f"(ΔC* {analysis['delta_chroma']:+.2f})"
            )
            self.hue_label.setText(
                f"h°ab  {analysis['hue_reference']:.1f}° → {analysis['hue_sample']:.1f}°  "
                f"(Δh {analysis['delta_hue']:+.1f}°)"
            )
            warnings = []
            if not base_display["in_gamut"]:
                warnings.append("Исходный цвет вне охвата sRGB.")
            if not added_display["in_gamut"]:
                warnings.append("Добавляемый цвет вне охвата sRGB.")
            if not result_display["in_gamut"]:
                warnings.append("Результат вне охвата sRGB; образец ограничен для экрана.")
            self.gamut_label.setText(" ".join(warnings))
            if self.plot_tabs.currentIndex() == 0:
                self.plot.set_conditions(illuminant, observer)
                self.plot.update_colors(base, added, result)
            else:
                if self.plot_3d is None:
                    from app.ui.lab_3d_plot import Lab3DPlot
                    self.plot_3d = Lab3DPlot()
                    self._space_layout.addWidget(self.plot_3d)
                self.plot_3d.set_conditions(illuminant, observer)
                self.plot_3d.update_colors(base, added, result, illuminant, observer)
            self._update_nearest_colors(result)
            self._arrange_swatches()
            self._last_result_display = result_display
        except (ValueError, TypeError, ArithmeticError) as exc:
            self.gamut_label.setText(f"Не удалось рассчитать цвет: {exc}")


    def _refresh_library_cache(self):
        """Cache Lab coordinates once; slider updates only run vectorized ΔE00."""
        condition = "/".join(self.conditions.currentData())
        self._candidates = [c for c in self.color_library if c.get("condition", condition) == condition]
        if self._candidates:
            self._library_lab = np.asarray(
                [(float(item["L"]), float(item["a"]), float(item["b"])) for item in self._candidates],
                dtype=float,
            ).reshape((-1, 3))
        else:
            self._library_lab = np.empty((0, 3), dtype=float)

    def _update_nearest_colors(self, result):
        if not self.color_library or self._library_lab.size == 0:
            modes = sorted({c["condition"] for c in self.color_library if "condition" in c})
            self.nearest_label.setText("Нет цветов для текущего режима. Выберите " + ", ".join(modes) + "°."
                                       if modes else "Библиотека пуста")
            for swatch in self.nearest_swatches:
                swatch.color_panel.setStyleSheet("")
                swatch.title_label.setText("Нет данных")
                swatch.value_label.setText("—")
                swatch.rgb_label.setText("—")
                swatch.hex_label.setText("")
                swatch.cmyk_label.setText("")
            return
        # colour-science supports broadcasting: compute all ΔE00 distances in one call
        # rather than invoking the conversion layer once per database record.
        distances = np.asarray(colour.delta_E(np.asarray(result, dtype=float), self._library_lab, method="CIE 2000"), dtype=float).reshape(-1)
        nearest_indices = np.argsort(distances)[:3]
        lines = ["3 ближайших цвета библиотеки (ΔE00):"]
        for rank, swatch in enumerate(self.nearest_swatches):
            if rank >= len(nearest_indices):
                swatch.color_panel.setStyleSheet("")
                swatch.title_label.setText("Нет данных")
                swatch.value_label.setText("—")
                swatch.rgb_label.setText("—")
                swatch.hex_label.setText("")
                swatch.cmyk_label.setText("")
                continue
            idx = int(nearest_indices[rank])
            item = self._candidates[idx]
            distance = float(distances[idx])
            lab = self._library_lab[idx]
            display = lab_to_srgb(lab, *self.conditions.currentData())
            cmyk = rgb_to_cmyk(display["rgb"], scale=255)
            swatch.title_label.setText(item["name"])
            swatch.set_color(lab, display, cmyk)
            code = f" · {item['code']}" if item.get("code") else ""
            if "condition" not in item:
                code += " · условия неизвестны"
            lines.append(f"{rank + 1}. {item['name']}{code} — ΔE00 {distance:.2f}")
        self.nearest_label.setText("\n".join(lines))

    def open_color_library(self):
        dialog = ColorLibraryDialog(
            self.color_library, self.base_input.value(), self.added_input.value(), self,
            condition="/".join(self.conditions.currentData())
        )
        dialog.exec()
        changed = dialog.colors != self.color_library
        self.color_library = dialog.colors
        self._refresh_library_cache()
        self._update_nearest_colors(mix_lab(self.base_input.value(), self.added_input.value(), self.proportion_spin.value() / 100.0))
        try:
            if changed or getattr(self, "_library_unsaved", False):
                save_json(self.library_path, self.color_library)
                self._library_unsaved = False
        except ValueError as exc:
            self._library_unsaved = True
            QMessageBox.warning(self, "Библиотека цветов",
                                f"{exc}\nИзменения только в памяти. Экспортируйте их перед выходом.")
        if dialog.selected_color:
            target, lab = dialog.selected_color
            fields = self.base_input.fields if target == "base" else self.added_input.fields
            for field, value in zip(fields, lab):
                field.setValue(value)

    @staticmethod
    def _delta_e_interpretation(value: float) -> str:
        # Heuristic guidance only; perception depends on material, lighting and viewing conditions.
        if value < 1.0:
            return "очень малое различие"
        if value < 2.0:
            return "малое различие"
        if value < 3.5:
            return "заметное различие"
        if value < 5.0:
            return "очевидное различие"
        return "большое различие"

    def copy_hex(self):
        if self._last_result_display:
            QGuiApplication.clipboard().setText(self._last_result_display["hex"])

    def copy_rgb(self):
        if self._last_result_display:
            rgb = self._last_result_display["rgb"]
            QGuiApplication.clipboard().setText(f"{rgb[0]}, {rgb[1]}, {rgb[2]}")
