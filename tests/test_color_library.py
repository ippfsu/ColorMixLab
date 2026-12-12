import json
import pytest
from app.core.color_library import validate_color, search_colors, save_json, load_json, save_csv, load_csv

COLORS = [
    {"name": "Warm red", "code": "R-01", "L": 52, "a": 61, "b": 38},
    {"name": "Ocean blue", "code": "B-02", "L": 42, "a": 3, "b": -45},
]

def test_search_by_name_and_code():
    assert len(search_colors(COLORS, "OCEAN")) == 1
    assert search_colors(COLORS, "R-01")[0]["name"] == "Warm red"
    assert len(search_colors(COLORS, "")) == 2

def test_validation_rejects_bad_lab():
    with pytest.raises(ValueError):
        validate_color({"name": "bad", "L": 120, "a": 0, "b": 0})

def test_json_roundtrip(tmp_path):
    p = tmp_path / "colors.json"
    save_json(p, COLORS)
    assert load_json(p) == COLORS

def test_csv_roundtrip(tmp_path):
    p = tmp_path / "colors.csv"
    save_csv(p, COLORS)
    loaded = load_csv(p)
    assert [x["name"] for x in loaded] == [x["name"] for x in COLORS]
    assert loaded[0]["L"] == COLORS[0]["L"]


def test_portable_library(tmp_path, monkeypatch):
    import sys
    from app.core.color_library import library_path, open_library

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "Программа" / "ColorMixLab.exe"))
    path = library_path()
    assert path == tmp_path / "Программа" / "colors.json"
    path.parent.mkdir()
    colors = open_library(path)
    assert len(colors) == 2390
    assert colors[0] == dict(name="6001 U", code="1", L=83.69, a=-1.27, b=42.54, condition="D65/10")
    assert colors[-1]["name"] == "Black 7 U"
    save_json(path, [])
    assert open_library(path) == []
    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        open_library(path)
    assert path.read_text() == "{"


def test_failed_replace_preserves_library(tmp_path, monkeypatch):
    from pathlib import Path
    path = tmp_path / "colors.json"
    save_json(path, COLORS)

    def fail(*args):
        raise PermissionError()

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(ValueError):
        save_json(path, [])
    assert load_json(path) == COLORS
    assert list(tmp_path.iterdir()) == [path]


def test_migration_and_backup(tmp_path):
    path = tmp_path / "colors.json"
    old = dict(name="6001 U", code="1", L=83.69, a=-1.27, b=42.54)
    original = json.dumps({"version": 1, "colors": [old, dict(old, L=81)]})
    path.write_text(original)
    colors = load_json(path)
    assert colors[0]["condition"] == "D65/10"
    assert "condition" not in colors[1]
    colors.append(dict(old, condition="D50/2"))
    save_json(path, colors)
    assert load_json(path) == colors
    backup = tmp_path / "colors.json.bak"
    assert backup.read_text() == original
    csv_path = tmp_path / "test.csv"
    save_csv(csv_path, colors)
    assert load_csv(csv_path) == colors
    path.write_text("{")
    with pytest.raises(ValueError):
        save_json(path, [])
    assert backup.read_text() == original
    assert path.read_text() == "{"


def test_conditions_are_validated():
    with pytest.raises(ValueError):
        validate_color(dict(COLORS[0], condition="D50/10"))
