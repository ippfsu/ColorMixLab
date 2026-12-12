"""Validated JSON/CSV storage for named Lab colors."""
from __future__ import annotations
import csv, json
import sys
from functools import lru_cache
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
    color = {"name": name, "code": code, "L": lab[0], "a": lab[1], "b": lab[2]}

    condition = item.get("condition")
    if condition:
        if condition not in ("D50/2", "D65/10"):
            raise ValueError(f"Неизвестные условия измерения: {condition}")
        color["condition"] = condition
    return color


def color_key(color):
    return color["name"].casefold(), color["code"].casefold(), color.get("condition")


BUNDLED = Path(__file__).resolve().parents[1] / "data" / "import.csv"


@lru_cache(maxsize=1)
def _reference_rows():
    return frozenset(tuple(c[k] for k in FIELDS) for c in _read_csv(BUNDLED))


def _restore_conditions(colors):
    for color in colors:
        if "condition" not in color and tuple(color[k] for k in FIELDS) in _reference_rows():
            color["condition"] = "D65/10"
    return colors


def load_json(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Не удалось прочитать JSON: {exc}") from exc
    if isinstance(raw, dict):
        if raw.get("version", 1) not in (1, 2):
            raise ValueError("Неподдерживаемая версия библиотеки")
        raw = raw.get("colors")
    if not isinstance(raw, list):
        raise ValueError("JSON должен содержать список записей или объект с ключом 'colors'")
    return _restore_conditions([validate_color(x) for x in raw])


def _atomic_write(target, content):
    temp_path = None
    try:
        with NamedTemporaryFile("wb", dir=target.parent, delete=False) as tmp:
            temp_path = Path(tmp.name)
            tmp.write(content)
        temp_path.replace(target)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def save_json(path, colors):
    data = [validate_color(x) for x in colors]
    content = json.dumps({"version": 2, "colors": data}, ensure_ascii=False, indent=2)
    target = Path(path)
    try:
        if target.name.lower() == "colors.json" and target.exists():
            load_json(target)  # Keep a damaged library and its last good backup intact.
            _atomic_write(target.with_suffix(".json.bak"), target.read_bytes())
        _atomic_write(target, content.encode("utf-8"))
    except OSError as exc:
        raise ValueError(f"Не удалось сохранить JSON: {exc}") from exc


def load_csv(path):
    return _restore_conditions(_read_csv(path))


def _read_csv(path):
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
            writer = csv.DictWriter(f, fieldnames=FIELDS + ("condition",))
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
    return load_csv(BUNDLED)
