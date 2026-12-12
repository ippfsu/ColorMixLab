import pytest
from app.core.color_analysis import chroma, hue_angle, analyze_change

def test_chroma_and_hue_quadrants():
    assert chroma((50, 3, 4)) == pytest.approx(5.0)
    assert hue_angle((50, 1, 0)) == pytest.approx(0.0)
    assert hue_angle((50, 0, 1)) == pytest.approx(90.0)
    assert hue_angle((50, -1, 0)) == pytest.approx(180.0)
    assert hue_angle((50, 0, -1)) == pytest.approx(270.0)

def test_change_metrics_and_wrapped_hue():
    result = analyze_change((50, 10, 0), (55, 0, 10))
    assert result["delta_L"] == pytest.approx(5)
    assert result["delta_chroma"] == pytest.approx(0)
    assert result["delta_hue"] == pytest.approx(90)
    wrapped = analyze_change((50, 10, -0.1), (50, 10, 0.1))
    assert abs(wrapped["delta_hue"]) < 2
