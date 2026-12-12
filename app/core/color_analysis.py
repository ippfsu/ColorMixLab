"""Additional descriptive metrics for CIE Lab colors."""
from __future__ import annotations
import math

def chroma(lab):
    """Return C*ab chroma from an (L*, a*, b*) triple."""
    _, a, b = map(float, lab)
    return math.hypot(a, b)

def hue_angle(lab):
    """Return CIE Lab hue angle h_ab in degrees [0, 360). Achromatic is 0."""
    _, a, b = map(float, lab)
    if math.hypot(a, b) < 1e-12:
        return 0.0
    return math.degrees(math.atan2(b, a)) % 360.0

def analyze_change(reference, sample):
    """Describe change from reference to sample using Lab, chroma and hue metrics."""
    ref = tuple(map(float, reference))
    sam = tuple(map(float, sample))
    c_ref, c_sam = chroma(ref), chroma(sam)
    h_ref, h_sam = hue_angle(ref), hue_angle(sam)
    dh = (h_sam - h_ref + 180.0) % 360.0 - 180.0
    return {
        "delta_L": sam[0] - ref[0],
        "delta_a": sam[1] - ref[1],
        "delta_b": sam[2] - ref[2],
        "chroma_reference": c_ref,
        "chroma_sample": c_sam,
        "delta_chroma": c_sam - c_ref,
        "hue_reference": h_ref,
        "hue_sample": h_sam,
        "delta_hue": dh,
    }
