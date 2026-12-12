import pytest
from app.core.conversions import lab_to_srgb, srgb_to_lab, hex_to_rgb


def test_lab_d50_white_maps_to_white():
    result = lab_to_srgb((100, 0, 0), "D50")
    assert result["rgb"] == (255, 255, 255)
    assert result["in_gamut"]


def test_lab_black_maps_to_black():
    result = lab_to_srgb((0, 0, 0), "D50")
    assert result["rgb"] == (0, 0, 0)


def test_neutral_gray_reference_approximately():
    # CIE Lab L*=50 neutral should display as a mid-gray, not RGB 50.
    result = lab_to_srgb((50, 0, 0), "D50")
    assert all(abs(c - result["rgb"][0]) <= 2 for c in result["rgb"])
    assert 115 <= result["rgb"][0] <= 120


def test_rgb_known_value_round_trip():
    lab = srgb_to_lab((255, 0, 0), "D65")
    assert lab[0] == pytest.approx(53.24, abs=0.15)
    assert lab[1] == pytest.approx(80.09, abs=0.2)
    assert lab[2] == pytest.approx(67.20, abs=0.2)


def test_hex_parser():
    assert hex_to_rgb("#12aBef") == (18, 171, 239)


@pytest.mark.parametrize("bad", ["#FFF", "GG0000", "12345"])
def test_bad_hex_rejected(bad):
    with pytest.raises(ValueError):
        hex_to_rgb(bad)


def test_out_of_gamut_flag():
    result = lab_to_srgb((60, 120, 120), "D50")
    assert result["in_gamut"] is False
    assert all(0 <= c <= 255 for c in result["rgb"])


@pytest.mark.parametrize("light,observer", [("D50", "2"), ("D65", "10")])
def test_rgb_roundtrip_conditions(light, observer):
    rgb = (18, 123, 241)
    lab = srgb_to_lab(rgb, light, observer)
    assert lab_to_srgb(lab, light, observer)["rgb"] == rgb


def test_dark_bytes():
    from app.core.conversions import rgb_to_cmyk
    assert srgb_to_lab((1, 1, 1), scale=255)[0] < 1
    assert rgb_to_cmyk((1, 1, 1), scale=255)[3] == 100
    assert rgb_to_cmyk((1, 1, 1), scale=1)[3] == 0


@pytest.mark.parametrize("mode", [("D50", "2"), ("D65", "10")])
def test_bulk_rgb_matches_single_colors(mode):
    import numpy as np
    from app.core.conversions import encoded_srgb
    labs = np.array([[50, 0, 0], [50, 115, 0], [50, -20, -40]])
    expected = [lab_to_srgb(lab, *mode)["rgb_float"] for lab in labs]
    np.testing.assert_allclose(encoded_srgb(labs, *mode), expected, atol=1e-12)
