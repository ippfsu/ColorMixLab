import pytest
from app.core.delta_e import delta_e_2000


def test_identical_colors_have_zero_delta_e():
    assert delta_e_2000((50, 0, 0), (50, 0, 0)) == pytest.approx(0.0, abs=1e-10)


def test_published_ciede2000_reference_pair():
    # Sharma et al. CIEDE2000 test pair 1; expected ΔE00 ≈ 2.0425.
    first = (50.0000, 2.6772, -79.7751)
    second = (50.0000, 0.0000, -82.7485)
    assert delta_e_2000(first, second) == pytest.approx(2.0425, abs=0.0002)


def test_bad_lab_rejected():
    with pytest.raises(ValueError):
        delta_e_2000((50, 0), (50, 0, 0))
