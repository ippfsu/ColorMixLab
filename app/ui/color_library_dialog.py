"""Shared library browser, colour entry and import review."""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDoubleSpinBox, QFileDialog,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton,
    QTableView, QVBoxLayout,
)
from app.core.color_library import (
    color_key, load_csv, load_json, save_csv, save_json, search_colors, validate_color,
)
from app.core.conversions import lab_to_srgb
from app.ui.theme import STYLE


def label(text, style="muted"):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, slot, style=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setAutoDefault(False)
    widget.clicked.connect(slot)
    return widget


def page(dialog, title):
    dialog.setWindowTitle(title)
    dialog.setStyleSheet(STYLE)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(18, 16, 18, 16)
    layout.setSpacing(12)
    return layout


def lab(color):
    return tuple(color[k] for k in ("L", "a", "b"))


@lru_cache(maxsize=512)
def chip(coords, mode):
    display = lab_to_srgb(coords, *mode.split("/"))
    pixmap = QPixmap(36, 22)
    pixmap.fill(QColor(display["hex"]))
    icon = QIcon(pixmap)
    # Qt otherwise tints the swatch with the row selection colour.
    icon.addPixmap(pixmap, QIcon.Mode.Selected)
    return icon


class ColorModel(QAbstractTableModel):
    headers = ("Название", "Код", "L*", "a*", "b*", "Условия")

    def __init__(self, mode, parent):
        super().__init__(parent)
        self.mode = mode
        self.rows = []

    def replace(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return len(self.headers)

    def headerData(self, section, orientation, role):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.headers[section]

    def data(self, index, role):
        if not index.isValid():
            return None
        c = self.rows[index.row()]
        col = index.column()
        if role == Qt.DecorationRole and col == 0:
            return chip(lab(c), c.get("condition", self.mode))
        if role == Qt.TextAlignmentRole and col:
            return Qt.AlignCenter
        if role == Qt.ToolTipRole:
            return c["name"] + "   " + c["code"]
        if role == Qt.DisplayRole:
            if col < 2:
                return c["name"] if col == 0 else c["code"] or "—"
            if col == 5:
                return c["condition"] + "°" if "condition" in c else "Неизвестны"
            return f"{lab(c)[col - 2]:.2f}"


def color_table(mode):
    table = QTableView()
    table.setModel(ColorModel(mode, table))
    table.setIconSize(QSize(36, 22))
    table.setShowGrid(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(35)
    table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
    table.horizontalHeader().setMinimumSectionSize(70)
    for i, width in enumerate((100, 76, 76, 76, 114), 1):
        table.setColumnWidth(i, width)
    return table


class AddColor(QDialog):
    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        layout = page(self, "Добавить цвет")
        layout.addWidget(label("Новый цвет   ·   " + owner.condition + "°", "heading"))
        self.sample = QLabel()
        self.sample.setFixedHeight(86)
        layout.addWidget(self.sample)
        self.source = QComboBox()
        self.source.addItems(["Исходный цвет", "Добавляемый цвет", "Ввести Lab вручную"])
        layout.addWidget(self.source)
        row = QHBoxLayout()
        self.fields = []
        for key in ("L*", "a*", "b*"):
            field = QDoubleSpinBox()
            field.setRange(0 if key == "L*" else -160, 100 if key == "L*" else 160)
            field.setDecimals(2)
            field.valueChanged.connect(self.preview)
            self.fields.append(field)
            row.addWidget(label(key))
            row.addWidget(field)
        layout.addLayout(row)
        self.name = QLineEdit()
        self.code = QLineEdit()
        for title, field in (("Название", self.name), ("Код (необязательно)", self.code)):
            layout.addWidget(label(title))
            layout.addWidget(field)
            field.textChanged.connect(self.check)
        self.message = label("", "error")
        layout.addWidget(self.message)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Отмена", self.reject))
        self.save = button("Добавить", self.accept, "primary")
        self.save.setDefault(True)
        actions.addWidget(self.save)
        layout.addLayout(actions)
        self.source.currentIndexChanged.connect(self.set_source)
        self.set_source(0)
        self.check()
        self.name.setFocus()

    def set_source(self, index):
        coords = (self.owner.current_base, self.owner.current_added, (50, 0, 0))[index]
        for field, value in zip(self.fields, coords):
            field.setReadOnly(index != 2)
            field.setButtonSymbols(field.ButtonSymbols.UpDownArrows if index == 2 else field.ButtonSymbols.NoButtons)
            field.setValue(value)
        self.preview()

    def preview(self):
        coords = tuple(f.value() for f in self.fields)
        display = lab_to_srgb(coords, *self.owner.condition.split("/"))
        self.sample.setStyleSheet(f"background: {display['hex']}; border-radius: 8px")
        self.sample.setToolTip(display["hex"] + ("" if display["in_gamut"] else " · Вне охвата sRGB"))

    def record(self):
        return validate_color(dict(name=self.name.text(), code=self.code.text(),
                                   condition=self.owner.condition,
                                   **{k: f.value() for k, f in zip("Lab", self.fields)}))

    def check(self):
        valid = bool(self.name.text().strip())
        duplicate = valid and color_key(self.record()) in self.owner.keys()
        self.message.setText("Цвет с таким именем, кодом и условиями уже есть." if duplicate else "")
        self.save.setEnabled(valid and not duplicate)


class ImportReview(QDialog):
    def __init__(self, owner, path, incoming):
        super().__init__(owner)
        layout = page(self, "Импорт цветов")
        self.resize(760, 490)
        layout.addWidget(label("Импорт цветов", "heading"))
        filename = label(Path(path).name)
        filename.setWordWrap(True)
        layout.addWidget(filename)
        keys = owner.keys()
        self.new = []
        for c in incoming:
            key = color_key(c)
            if key not in keys:
                keys.add(key)
                self.new.append(c)
        layout.addWidget(label(f"В файле  {len(incoming)}      Новых  {len(self.new)}      "
                               f"Повторов  {len(incoming) - len(self.new)}"))
        table = color_table(owner.condition)
        table.model().replace(self.new)
        layout.addWidget(table)
        note = ("Показаны новые цвета. Совпадения по имени, коду и условиям будут пропущены."
                if self.new else "Новых цветов нет. Библиотека останется без изменений.")
        layout.addWidget(label(note))
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button("Отмена", self.reject))
        self.confirm = button(f"Добавить ({len(self.new)})", self.accept, "primary")
        self.confirm.setEnabled(bool(self.new))
        actions.addWidget(self.confirm)
        layout.addLayout(actions)


class ColorLibraryDialog(QDialog):
    def __init__(self, colors, current_base, current_added, parent=None, *,
                 condition="D65/10", picker=False):
        super().__init__(parent)
        self.colors = [validate_color(c) for c in colors]
        self.current_base, self.current_added = current_base, current_added
        self.condition = condition
        self.selected_color = None
        self.picker = picker
        title = "Выбор цвета" if picker else "Библиотека цветов"
        layout = page(self, title)
        self.resize(860, 570)
        header = QHBoxLayout()
        header.addWidget(label(title, "heading"))
        header.addWidget(label("   " + condition + "°"))
        header.addStretch()
        if not picker:
            header.addWidget(button("Импорт…", self.import_file))
            header.addWidget(button("Экспорт…", self.export_file))
            header.addWidget(button("+ Добавить цвет", self.add_color, "primary"))
        layout.addLayout(header)
        tools = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText("Поиск по названию или коду")
        tools.addWidget(self.search)
        self.count = label("")
        tools.addWidget(self.count)
        layout.addLayout(tools)
        self.table = color_table(condition)
        self.table.setMinimumWidth(620)
        layout.addWidget(self.table, 1)
        self.note = label("")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        actions = QHBoxLayout()
        if not picker:
            self.delete = button("Удалить…", self.delete_selected, "danger")
            actions.addWidget(self.delete)
        actions.addStretch()
        actions.addWidget(button("Отмена" if picker else "Закрыть", self.reject))
        if not picker:
            self.added = button("Как добавляемый", lambda: self.apply_selected("added"))
            actions.addWidget(self.added)
        self.base = button("Выбрать" if picker else "Как исходный",
                           lambda: self.apply_selected("base"), "primary")
        actions.addWidget(self.base)
        layout.addLayout(actions)
        self.table.doubleClicked.connect(lambda: self.apply_selected("base"))
        self.table.selectionModel().selectionChanged.connect(self.update_actions)
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(self.base.click)
        self.refresh()
        self.search.setFocus()

    def keys(self):
        return {color_key(c) for c in self.colors}

    def refresh(self):
        rows = search_colors(self.colors, self.search.text())
        self.table.model().replace(rows)
        self.count.setText(f"  {len(rows)} из {len(self.colors)}")
        if rows:
            self.table.selectRow(0)
        self.update_actions()

    def selected(self):
        selected = self.table.selectionModel().selectedRows()
        return self.table.model().rows[selected[0].row()] if selected else None

    def update_actions(self):
        color = self.selected()
        compatible = color is not None and color.get("condition", self.condition) == self.condition
        self.base.setEnabled(compatible)
        if not self.picker:
            self.added.setEnabled(compatible)
            self.delete.setEnabled(color is not None)
        if not color:
            text = "Нет совпадений. Измените запрос." if self.search.text() else "Нет доступных цветов."
        elif not compatible:
            text = f"Для выбора переключите главное окно в режим {color['condition']}°."
        else:
            display = lab_to_srgb(lab(color), *self.condition.split("/"))
            text = f"{color['name']}    ·    {display['hex']}    ·    RGB  " + " / ".join(map(str, display["rgb"]))
            if "condition" not in color:
                text += "    ·    Условия неизвестны"
            if not display["in_gamut"]:
                text += "    ·    Вне охвата sRGB"
        self.note.setText(text)

    def apply_selected(self, target):
        c = self.selected()
        if c and c.get("condition", self.condition) == self.condition:
            self.selected_color = (target, lab(c))
            self.accept()

    def append(self, colors):
        first = len(self.colors)
        self.colors.extend(colors)
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.refresh()
        self.table.selectRow(first)
        self.table.scrollTo(self.table.currentIndex())

    def add_color(self):
        dialog = AddColor(self)
        if dialog.exec():
            self.append([dialog.record()])

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Импорт библиотеки", "", "Цвета (*.json *.csv)")
        if not path:
            return
        try:
            incoming = load_json(path) if path.lower().endswith(".json") else load_csv(path)
        except ValueError as exc:
            QMessageBox.critical(self, "Ошибка импорта", str(exc))
            return
        review = ImportReview(self, path, incoming)
        if review.exec() and review.new:
            self.append(review.new)

    def delete_selected(self):
        c = self.selected()
        if not c:
            QMessageBox.information(self, "Библиотека", "Сначала выберите цвет в таблице.")
            return
        answer = QMessageBox.question(
            self,
            "Удаление цвета",
            f"Удалить цвет «{c['name']}» (код: {c['code'] or 'не указан'}) из библиотеки?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        # Remove by full record identity so similarly named/code entries remain untouched.
        self.colors.remove(c)
        self.refresh()

    def export_file(self):
        path, selected_filter = QFileDialog.getSaveFileName(
            self, "Экспорт библиотеки", "colors.json", "JSON (*.json);;CSV (*.csv)"
        )
        if not path:
            return
        if not path.lower().endswith((".json", ".csv")):
            path += ".csv" if "CSV" in selected_filter else ".json"
        save = save_csv if path.lower().endswith(".csv") else save_json
        try:
            save(path, self.colors)
        except ValueError as exc:
            QMessageBox.critical(self, "Ошибка экспорта", str(exc))
            return
        QMessageBox.information(self, "Экспорт", f"Сохранено записей: {len(self.colors)}")
