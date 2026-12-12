"""Independent Lab target fitting workspace."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from app.core.color_library import search_colors
from app.core.conversions import lab_to_srgb
from app.core.mixing import fit_proportions


def pick_color(parent, colors):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Выбор из библиотеки")
    dialog.resize(520, 460)
    layout = QVBoxLayout(dialog)
    search = QLineEdit()
    search.setPlaceholderText("Название или код…")
    items = QListWidget()
    buttons = QDialogButtonBox()
    choose = buttons.addButton("Выбрать", QDialogButtonBox.ButtonRole.AcceptRole)
    buttons.addButton("Отмена", QDialogButtonBox.ButtonRole.RejectRole)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    items.itemDoubleClicked.connect(dialog.accept)
    for widget in (search, items, buttons):
        layout.addWidget(widget)

    def refresh():
        matches = search_colors(colors, search.text())
        items.clear()
        for color in matches:
            label = f"{color['name']}   {color['code']}    ·    Lab {color['L']}  {color['a']}  {color['b']}"
            if not color.get("condition"):
                label += "   ·   условия неизвестны"
            items.addItem(label)
        choose.setEnabled(bool(matches))
        items.setCurrentRow(0)
        if not matches:
            items.addItem("Нет подходящих цветов. Проверьте поиск и режим измерения.")
            items.item(0).setFlags(Qt.ItemFlag.NoItemFlags)

    search.textChanged.connect(refresh)
    refresh()
    if dialog.exec() and items.currentRow() >= 0:
        matches = search_colors(colors, search.text())
        if matches:
            return matches[items.currentRow()]


class ColorRow(QWidget):
    changed = Signal()

    def __init__(self, placeholder, conditions, colors):
        super().__init__()
        self.conditions = conditions
        self.colors = colors
        self.condition = None
        self.layout_row = QHBoxLayout(self)
        self.layout_row.setContentsMargins(0, 2, 0, 2)
        self.patch = QLabel()
        self.patch.setFixedSize(34, 30)
        self.layout_row.addWidget(self.patch)
        self.name = QLineEdit()
        self.name.setPlaceholderText(placeholder)
        self.name.setMinimumWidth(120)
        self.layout_row.addWidget(self.name, 1)
        self.fields = []
        for label, low, high in (("L*", 0, 100), ("a*", -160, 160), ("b*", -160, 160)):
            field = QDoubleSpinBox()
            field.setRange(low, high)
            field.setDecimals(2)
            field.setValue(50 if label == "L*" else 0)
            field.setKeyboardTracking(False)
            field.valueChanged.connect(self.edited)
            self.fields.append(field)
            self.layout_row.addWidget(QLabel(label))
            self.layout_row.addWidget(field)
        self.choose = QPushButton("Из библиотеки…")
        self.choose.clicked.connect(self.pick)
        self.layout_row.addWidget(self.choose)
        self.preview()

    def lab(self):
        return tuple(field.value() for field in self.fields)

    def preview(self):
        hex_color = lab_to_srgb(self.lab(), *self.conditions.currentData())["hex"]
        self.patch.setStyleSheet(f"background: {hex_color}; border: 1px solid #888")
        self.patch.setToolTip(hex_color)

    def edited(self):
        self.condition = None
        self.preview()
        self.changed.emit()

    def pick(self):
        color = pick_color(self, self.colors())
        if color is None:
            return
        self.name.setText(color["name"])
        for field, key in zip(self.fields, ("L", "a", "b")):
            field.setValue(color[key])
        self.condition = color.get("condition")
        self.changed.emit()


class ProportionsTab(QWidget):
    def __init__(self, conditions, colors):
        super().__init__()
        self.conditions = conditions
        self.colors = colors
        self.rows = []
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>Целевой цвет</b>"))
        self.target = ColorRow("Название цели", conditions, colors)
        self.target.changed.connect(self.invalidate)
        layout.addWidget(self.target)
        header = QHBoxLayout()
        self.count = QLabel()
        header.addWidget(self.count)
        header.addStretch()
        self.add = QPushButton("+ Добавить цвет")
        self.add.clicked.connect(self.add_row)
        header.addWidget(self.add)
        layout.addLayout(header)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.list_layout = QVBoxLayout(body)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(body)
        layout.addWidget(scroll, 1)
        self.calculate = QPushButton("Подобрать пропорции")
        self.calculate.clicked.connect(self.fit)
        self.result = QLabel()
        self.result.setWordWrap(True)
        self.result.setTextFormat(Qt.TextFormat.PlainText)
        self.result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.calculate)
        summary = QHBoxLayout()
        self.predicted = QLabel()
        self.predicted.setFixedSize(34, 30)
        summary.addWidget(self.predicted)
        summary.addWidget(self.result, 1)
        layout.addLayout(summary)
        layout.addWidget(QLabel("Линейная модель Lab даёт приблизительную оценку. Для печати требуется пробная выкраска."))
        for _ in range(2):
            self.add_row()
        conditions.currentIndexChanged.connect(self.mode_changed)

    def add_row(self):
        if len(self.rows) >= 10:
            return
        row = ColorRow("Название цвета", self.conditions, self.colors)
        row.share = QLabel()
        row.share.setMinimumWidth(65)
        row.share.setStyleSheet("font-weight: bold")
        row.remove = QPushButton("Удалить")
        row.remove.clicked.connect(lambda: self.remove_row(row))
        row.layout_row.addWidget(row.share)
        row.layout_row.addWidget(row.remove)
        row.changed.connect(self.invalidate)
        self.rows.append(row)
        self.list_layout.addWidget(row)
        self.invalidate()

    def remove_row(self, row):
        if len(self.rows) > 1:
            self.rows.remove(row)
            self.list_layout.removeWidget(row)
            row.deleteLater()
            self.invalidate()

    def mode_changed(self):
        for row in [self.target, *self.rows]:
            row.preview()
        self.invalidate()

    def invalidate(self):
        self.predicted.hide()
        self.add.setEnabled(len(self.rows) < 10)
        self.count.setText(f"<b>Имеющиеся цвета · {len(self.rows)} из 10</b>")
        for row in self.rows:
            row.remove.setEnabled(len(self.rows) > 1)
            row.share.setText("—")
        mode = "/".join(self.conditions.currentData())
        mismatch = False
        for row in [self.target, *self.rows]:
            conflict = row.condition and row.condition != mode
            row.name.setStyleSheet("border: 2px solid #c75c24" if conflict else "")
            if conflict:
                mismatch = True
        self.calculate.setEnabled(not mismatch)
        self.result.setText("Выделенные цвета измерены в другом режиме. Замените их или верните прежний режим."
                            if mismatch else "Введите Lab или выберите цвета из библиотеки.")

    def fit(self):
        units, lab, error = fit_proportions([row.lab() for row in self.rows], self.target.lab())
        for row, value in zip(self.rows, units):
            row.share.setText(f"{value / 10:.1f} %")
        display = lab_to_srgb(lab, *self.conditions.currentData())
        self.predicted.setStyleSheet(f"background: {display['hex']}; border: 1px solid #888")
        self.predicted.show()
        warning = "" if display["in_gamut"] else "    ·    Вне охвата sRGB"
        self.result.setText(f"Итого 100 %    ·    Расчётный Lab  {lab[0]:.2f}   {lab[1]:.2f}   {lab[2]:.2f}"
                            f"    ·    ΔE00 до цели  {error:.2f}{warning}")
