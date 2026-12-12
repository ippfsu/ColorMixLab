"""Searchable color-library dialog with CSV/JSON import and export."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QTableWidget,
    QTableWidgetItem, QPushButton, QFileDialog, QMessageBox, QLabel, QInputDialog)
from app.core.color_library import load_json, save_json, load_csv, save_csv, search_colors, validate_color, color_key

class ColorLibraryDialog(QDialog):
    def __init__(self, colors, current_base, current_added, parent=None, *, condition="D65/10"):
        super().__init__(parent)
        self.setWindowTitle("Библиотека цветов Lab")
        self.resize(760, 480)
        self.colors = [validate_color(c) for c in colors]
        self.current_base, self.current_added = current_base, current_added
        self.selected_color = None
        self.condition = condition
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"Текущий режим {condition}°. Для выбора цвета с другими условиями смените режим в главном окне."))
        self.search = QLineEdit(); self.search.setPlaceholderText("Название или код…")
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.search)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Название", "Код", "L*", "a*", "b*", "Условия"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(lambda: self.apply_selected("base"))
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)
        row = QHBoxLayout()
        for text, slot in [("Добавить текущий исходный", self.add_base), ("Добавить текущий добавляемый", self.add_added), ("Импорт…", self.import_file), ("Экспорт…", self.export_file)]:
            b = QPushButton(text); b.clicked.connect(slot); row.addWidget(b)
        delete_btn = QPushButton("Удалить выбранный")
        delete_btn.clicked.connect(self.delete_selected)
        row.addWidget(delete_btn)
        layout.addLayout(row)
        row2 = QHBoxLayout()
        self.apply_base_btn = QPushButton("Выбрать как исходный")
        self.apply_added_btn = QPushButton("Выбрать как добавляемый")
        fit_btn = QPushButton("Подобрать долю к выбранному цвету")
        fit_btn.clicked.connect(lambda: self.apply_selected("target"))
        row2.addWidget(fit_btn)
        close_btn = QPushButton("Закрыть")
        self.apply_base_btn.clicked.connect(lambda: self.apply_selected("base"))
        self.apply_added_btn.clicked.connect(lambda: self.apply_selected("added"))
        close_btn.clicked.connect(self.reject)
        row2.addWidget(self.apply_base_btn); row2.addWidget(self.apply_added_btn); row2.addStretch(); row2.addWidget(close_btn)
        layout.addLayout(row2)
        self.refresh()

    def refresh(self, *_):
        shown = search_colors(self.colors, self.search.text())
        self.table.setRowCount(len(shown))
        for r, c in enumerate(shown):
            vals = [c["name"], c["code"], f'{c["L"]:.2f}', f'{c["a"]:.2f}', f'{c["b"]:.2f}']
            vals.append(c["condition"] + "°" if "condition" in c else "Неизвестны")
            for col, value in enumerate(vals): self.table.setItem(r, col, QTableWidgetItem(value))
        self.table.resizeColumnsToContents()

    def selected(self):
        r = self.table.currentRow()
        if r < 0: return None
        visible = search_colors(self.colors, self.search.text())
        return visible[r] if r < len(visible) else None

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

    def apply_selected(self, target):
        c = self.selected()
        if not c:
            QMessageBox.information(self, "Библиотека", "Сначала выберите цвет в таблице."); return
        if c.get("condition", self.condition) != self.condition:
            QMessageBox.warning(self, "Условия измерения", f"Сначала выберите режим {c['condition']}°.")
            return
        self.selected_color = (target, (c["L"], c["a"], c["b"]))
        self.accept()

    def add_color(self, lab, default_name):
        name, ok = QInputDialog.getText(self, "Новый цвет", "Название цвета:", text=default_name)
        if not ok: return
        code, ok = QInputDialog.getText(self, "Код цвета", "Код (необязательно):")
        if not ok: return
        try: c = validate_color({"name": name, "code": code, "L": lab[0], "a": lab[1], "b": lab[2], "condition": self.condition})
        except ValueError as e: QMessageBox.warning(self, "Некорректные данные", str(e)); return
        if any(color_key(x) == color_key(c) for x in self.colors):
            QMessageBox.warning(self, "Дубликат", "Цвет с таким названием и кодом уже есть."); return
        self.colors.append(c); self.refresh()

    def add_base(self): self.add_color(self.current_base, "Новый исходный цвет")
    def add_added(self): self.add_color(self.current_added, "Новый добавляемый цвет")

    def import_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Импорт библиотеки", "", "Цвета (*.json *.csv)")
        if not path: return
        try: incoming = load_json(path) if path.lower().endswith(".json") else load_csv(path)
        except ValueError as e: QMessageBox.critical(self, "Ошибка импорта", str(e)); return
        keys = {color_key(x) for x in self.colors}
        added = 0
        for c in incoming:
            key = color_key(c)
            if key not in keys: self.colors.append(c); keys.add(key); added += 1
        self.refresh(); QMessageBox.information(self, "Импорт завершён", f"Прочитано: {len(incoming)}. Добавлено новых: {added}.")

    def export_file(self):
        path, selected_filter = QFileDialog.getSaveFileName(self, "Экспорт библиотеки", "colors.json", "JSON (*.json);;CSV (*.csv)")
        if not path: return
        if not path.lower().endswith((".json", ".csv")): path += ".csv" if "CSV" in selected_filter else ".json"
        try: save_csv(path, self.colors) if path.lower().endswith(".csv") else save_json(path, self.colors)
        except ValueError as e: QMessageBox.critical(self, "Ошибка экспорта", str(e)); return
        QMessageBox.information(self, "Экспорт", f"Сохранено записей: {len(self.colors)}")
