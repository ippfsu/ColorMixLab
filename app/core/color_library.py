"""Validated JSON/CSV storage for named Lab colors."""
from __future__ import annotations
import csv, json
import sys
from tempfile import NamedTemporaryFile
from pathlib import Path

FIELDS = ("name", "code", "L", "a", "b")


def validate_color(item):
    if not isinstance(item, dict):
        raise ValueError("Каждая запись должна быть объектом")
    name = str(item.get("name", "")).strip()
    code = str(item.get("code", "")).strip()
    try:
        lab = tuple(float(item[k]) for k in ("L", "a", "b"))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Для записи нужны числовые поля L, a, b") from exc
    if not name:
        raise ValueError("У каждой записи должно быть имя")
    if not all(map(lambda x: x == x and abs(x) != float("inf"), lab)):
        raise ValueError("Координаты Lab должны быть конечными числами")
    if not 0 <= lab[0] <= 100 or not -160 <= lab[1] <= 160 or not -160 <= lab[2] <= 160:
        raise ValueError("Координаты вне допустимых диапазонов: L 0–100, a/b −160…160")
    return {"name": name, "code": code, "L": lab[0], "a": lab[1], "b": lab[2]}


def load_json(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать JSON: {exc}") from exc
    if isinstance(raw, dict):
        raw = raw.get("colors")
    if not isinstance(raw, list):
        raise ValueError("JSON должен содержать список записей или объект с ключом 'colors'")
    return [validate_color(x) for x in raw]


def save_json(path, colors):
    data = [validate_color(x) for x in colors]
    temp_path = None
    try:
        target = Path(path)
        with NamedTemporaryFile("w", dir=target.parent, encoding="utf-8",
                                delete=False) as tmp:
            temp_path = Path(tmp.name)
            json.dump({"version": 1, "colors": data}, tmp, ensure_ascii=False, indent=2)
        temp_path.replace(target)
    except OSError as exc:
        raise ValueError(f"Не удалось сохранить JSON: {exc}") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def load_csv(path):
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            missing = set(FIELDS) - set(reader.fieldnames or [])
            if missing:
                raise ValueError("В CSV отсутствуют столбцы: " + ", ".join(sorted(missing)))
            return [validate_color(row) for row in reader]
    except OSError as exc:
        raise ValueError(f"Не удалось прочитать CSV: {exc}") from exc


def save_csv(path, colors):
    try:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(validate_color(x) for x in colors)
    except OSError as exc:
        raise ValueError(f"Не удалось сохранить CSV: {exc}") from exc


def search_colors(colors, query):
    q = query.casefold().strip()
    if not q:
        return list(colors)
    return [c for c in colors if q in c["name"].casefold() or q in c["code"].casefold()]


def library_path():
    root = (Path(sys.executable).resolve().parent if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[2])
    return root / "colors.json"


def open_library(path):
    if path.exists():
        return load_json(path)
    return load_csv(Path(__file__).resolve().parents[1] / "data" / "import.csv")
