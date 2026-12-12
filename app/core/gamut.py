"""sRGB gamut helpers."""
from .conversions import lab_to_srgb


def check_srgb_gamut(lab, illuminant="D50") -> bool:
    return bool(lab_to_srgb(lab, illuminant)["in_gamut"])


def display_rgb(lab, illuminant="D50") -> tuple[int, int, int]:
    """Return clipped 8-bit RGB for an on-screen swatch."""
    return tuple(lab_to_srgb(lab, illuminant)["rgb"])
