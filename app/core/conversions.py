"""Color conversions for ColorMix Lab.

Default Lab conditions: CIE Lab, D50 white point, 2-degree observer.
Uses colour-science rather than hand-written RGB/Lab approximations.
"""
from __future__ import annotations

from typing import Iterable
import numpy as np
from app.core.colour_backend import colour

D50 = colour.CCS_ILLUMINANTS["CIE 1931 2 Degree Standard Observer"]["D50"]
D65 = colour.CCS_ILLUMINANTS["CIE 1931 2 Degree Standard Observer"]["D65"]
D65_10 = colour.CCS_ILLUMINANTS["CIE 1964 10 Degree Standard Observer"]["D65"]
# Derive both matrices from the same primaries to avoid rounding errors at white.
SRGB = colour.RGB_COLOURSPACES["sRGB"].copy()
SRGB.use_derived_transformation_matrices(True)


def _triple(values: Iterable[float], name: str) -> np.ndarray:
    try:
        arr = np.asarray(tuple(values), dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must contain three numeric values") from exc
    if arr.shape != (3,) or not np.all(np.isfinite(arr)):
        raise ValueError(f"{name} must contain exactly three finite numeric values")
    return arr


def lab_to_xyz(lab: Iterable[float], illuminant: str = "D50", observer: str = "2") -> np.ndarray:
    """Convert CIE Lab to XYZ, returning XYZ on a 0–1 scale."""
    values = _triple(lab, "Lab")
    white = _white_point(illuminant, observer)
    return colour.Lab_to_XYZ(values, illuminant=white)


def xyz_to_lab(xyz: Iterable[float], illuminant: str = "D50", observer: str = "2") -> np.ndarray:
    """Convert XYZ (0–1 scale) to CIE Lab."""
    values = _triple(xyz, "XYZ")
    return colour.XYZ_to_Lab(values, illuminant=_white_point(illuminant, observer))


def _white_point(illuminant: str, observer: str = "2"):
    key = illuminant.upper()
    obs = str(observer).replace("°", "").strip()
    if key == "D50" and obs == "2":
        return D50
    if key == "D65" and obs == "2":
        return D65
    if key == "D65" and obs == "10":
        return D65_10
    raise ValueError("Supported conditions: D50/2° or D65/10° (D65/2° also supported internally).")


def encoded_srgb(values, illuminant, observer):
    """Convert a Lab triple or an array of triples without clipping."""
    xyz = colour.Lab_to_XYZ(values, illuminant=_white_point(illuminant, observer))
    # sRGB's reference white is D65. Adapt XYZ when input Lab uses D50.
    if illuminant.upper() != "D65":
        xyz = colour.adaptation.chromatic_adaptation(
            xyz, colour.xy_to_XYZ(_white_point(illuminant, observer)),
            colour.xy_to_XYZ(D65), method="Von Kries", transform="Bradford"
        )
    linear_rgb = colour.XYZ_to_RGB(
        xyz, SRGB, apply_cctf_encoding=False
    )
    return SRGB.cctf_encoding(linear_rgb)


def lab_to_srgb(lab: Iterable[float], illuminant: str = "D50", observer: str = "2") -> dict:
    """Convert Lab to display sRGB.

    Returns raw encoded sRGB coordinates, an in-gamut flag, clipped 8-bit
    RGB, and HEX. Out-of-gamut Lab is not modified by this display conversion.
    """
    values = _triple(lab, "Lab")
    encoded_rgb = encoded_srgb(values, illuminant, observer)
    in_gamut = bool(np.all(encoded_rgb >= -1e-7) and np.all(encoded_rgb <= 1 + 1e-7))
    clipped = np.clip(encoded_rgb, 0.0, 1.0)
    rgb8 = tuple(int(round(float(c) * 255)) for c in clipped)
    return {
        "rgb_float": tuple(float(x) for x in encoded_rgb),
        "in_gamut": in_gamut,
        "rgb": rgb8,
        "hex": "#{:02X}{:02X}{:02X}".format(*rgb8),
    }


def _normalized_rgb(rgb, scale):
    values = _triple(rgb, "RGB")
    if scale is None:
        scale = 1 if np.max(values) <= 1 else 255
    if scale not in (1, 255) or np.any(values < 0) or np.any(values > scale):
        raise ValueError("RGB values must match scale 1 or 255")
    return values / scale


def srgb_to_lab(rgb: Iterable[int | float], illuminant: str = "D50",
                observer: str = "2", *, scale=None) -> tuple[float, float, float]:
    """Pass scale=255 for bytes or 1 for normalized RGB. None keeps auto detection."""
    normalized = _normalized_rgb(rgb, scale)
    encoded = np.asarray(normalized, dtype=float)
    linear = SRGB.cctf_decoding(encoded)
    xyz_d65 = colour.RGB_to_XYZ(linear, SRGB, apply_cctf_encoding=False)
    if illuminant.upper() != "D65":
        xyz = colour.adaptation.chromatic_adaptation(
            xyz_d65, colour.xy_to_XYZ(D65),
            colour.xy_to_XYZ(_white_point(illuminant, observer)), method="Von Kries", transform="Bradford"
        )
    else:
        xyz = xyz_d65
    lab = xyz_to_lab(xyz, illuminant, observer)
    return tuple(float(x) for x in lab)


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    text = value.strip()
    if text.startswith("#"):
        text = text[1:]
    if len(text) != 6:
        raise ValueError("HEX must have six hexadecimal digits, optionally prefixed with #")
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError as exc:
        raise ValueError("HEX contains non-hexadecimal characters") from exc


def rgb_to_cmyk(rgb: Iterable[int | float], *, scale=None) -> tuple[int, int, int, int]:
    """Convert display RGB to simple process CMYK percentages (not ICC-managed)."""
    r, g, b = _normalized_rgb(rgb, scale)
    k = 1.0 - max(r, g, b)
    if k >= 1.0 - 1e-12:
        c = m = y = 0.0
    else:
        c = (1.0 - r - k) / (1.0 - k)
        m = (1.0 - g - k) / (1.0 - k)
        y = (1.0 - b - k) / (1.0 - k)
    return tuple(int(round(v * 100)) for v in (c, m, y, k))
