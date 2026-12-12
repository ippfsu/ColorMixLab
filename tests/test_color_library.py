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
