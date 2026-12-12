from __future__ import annotations

from pathlib import Path
from typing import Any
import cv2
import numpy as np


def inspect_single_photo(image_path: Path | str | None) -> dict[str, Any]:
    """
    Perform basic OpenCV pixel/edge inspection on a single uploaded photograph.
    Clearly reports objective image metrics (not a trained object detector).
    """
    if not image_path:
        return {"readable": False, "reason": "No image path provided."}

    path = Path(image_path)
    if not path.exists():
        return {"readable": False, "reason": f"Image file not found: {path.name}"}

    img = cv2.imread(str(path))
    if img is None:
        return {"readable": False, "reason": "File could not be decoded as an image."}

    resized = cv2.resize(img, (256, 256), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)

    edges = cv2.Canny(gray, 60, 160)
    edge_density = float(np.mean(edges > 0))
    mean_brightness = float(np.mean(gray))

    # Coarse dominant tone heuristic in HSV space
    mean_sat = float(np.mean(hsv[:, :, 1]))
    mean_hue = float(np.mean(hsv[:, :, 0]))
    if mean_sat < 35:
        dominant_tone = "neutral_gray_or_water"
    elif 35 <= mean_hue <= 85:
        dominant_tone = "green_organic_tone"
    elif 10 <= mean_hue < 35:
        dominant_tone = "brown_silt_or_dry_debris"
    else:
        dominant_tone = "mixed_color_scene"

    return {
        "readable": True,
        "width": int(img.shape[1]),
        "height": int(img.shape[0]),
        "edge_density": round(edge_density, 4),
        "mean_brightness": round(mean_brightness, 1),
        "dominant_tone": dominant_tone,
        "analysis_method": "opencv_basic_pixel_edge_stats",
    }


def compare_before_after_photos(
    before_path: Path | str | None,
    after_path: Path | str | None,
) -> dict[str, Any]:
    """
    Compare before-cleaning and after-cleaning photographs using OpenCV.

    Returns one of three verdicts:
      - 'Improvement detected'
      - 'No clear improvement'
      - 'Manual verification required'

    Always requires human verification and accounts for changes in camera angle,
    lighting, standing water reflections, and perspective.
    """
    caveats = [
        "Automated pixel/edge comparison cannot prove drainage cleaning succeeded.",
        "Camera angle, shadows, time-of-day lighting, and standing water reflections strongly affect image metrics.",
        "Final sign-off always requires human supervisor verification.",
    ]

    if not before_path or not after_path:
        return {
            "verdict": "Manual verification required",
            "human_verification_required": True,
            "comparable": False,
            "reason": "Both before-cleaning and after-cleaning photos are needed for visual comparison.",
            "metrics": None,
            "caveats": caveats,
        }

    b_path = Path(before_path)
    a_path = Path(after_path)
    if not b_path.exists() or not a_path.exists():
        return {
            "verdict": "Manual verification required",
            "human_verification_required": True,
            "comparable": False,
            "reason": "One or both image files could not be found on disk.",
            "metrics": None,
            "caveats": caveats,
        }

    img_before = cv2.imread(str(b_path))
    img_after = cv2.imread(str(a_path))
    if img_before is None or img_after is None:
        return {
            "verdict": "Manual verification required",
            "human_verification_required": True,
            "comparable": False,
            "reason": "One or both uploaded files could not be decoded as valid images.",
            "metrics": None,
            "caveats": caveats,
        }

    b_res = cv2.resize(img_before, (320, 240), interpolation=cv2.INTER_AREA)
    a_res = cv2.resize(img_after, (320, 240), interpolation=cv2.INTER_AREA)

    b_gray = cv2.cvtColor(b_res, cv2.COLOR_BGR2GRAY)
    a_gray = cv2.cvtColor(a_res, cv2.COLOR_BGR2GRAY)

    b_edges = cv2.Canny(b_gray, 60, 160)
    a_edges = cv2.Canny(a_gray, 60, 160)
    b_edge_density = float(np.mean(b_edges > 0))
    a_edge_density = float(np.mean(a_edges > 0))
    edge_reduction = round(b_edge_density - a_edge_density, 4)

    b_bright = float(np.mean(b_gray))
    a_bright = float(np.mean(a_gray))
    brightness_delta = round(abs(a_bright - b_bright), 1)

    # Histogram correlation as rough scene/perspective consistency check
    hist_b = cv2.calcHist([b_gray], [0], None, [32], [0, 256])
    hist_a = cv2.calcHist([a_gray], [0], None, [32], [0, 256])
    cv2.normalize(hist_b, hist_b)
    cv2.normalize(hist_a, hist_a)
    hist_corr = round(float(cv2.compareHist(hist_b, hist_a, cv2.HISTCMP_CORREL)), 3)

    # Pixel-level normalized MAE to detect near-identical images vs completely shifted framing
    mae = round(float(np.mean(np.abs(b_gray.astype(float) - a_gray.astype(float)))) / 255.0, 4)

    lighting_or_angle_shift = brightness_delta > 48.0 or hist_corr < 0.25

    if lighting_or_angle_shift:
        verdict = "Manual verification required"
        reason = (
            f"Large lighting or camera-angle/scene difference detected (brightness delta {brightness_delta:.1f}, "
            f"histogram correlation {hist_corr:.2f}). Automated comparison is unreliable."
        )
    elif edge_reduction >= 0.03 and mae >= 0.03:
        verdict = "Improvement detected"
        reason = (
            f"Surface visual clutter/edge density decreased by {edge_reduction * 100:.1f} percentage points "
            f"(before {b_edge_density:.3f} -> after {a_edge_density:.3f}) under consistent lighting. "
            "Human verification is still required to confirm hydraulic clearance."
        )
    elif mae < 0.015 and abs(edge_reduction) < 0.01:
        verdict = "No clear improvement"
        reason = (
            f"Before and after images show minimal visual change (pixel MAE {mae:.3f}, edge delta {edge_reduction:+.3f})."
        )
    elif edge_reduction <= -0.015:
        verdict = "No clear improvement"
        reason = (
            f"Surface clutter/edge density did not decrease (before {b_edge_density:.3f} -> after {a_edge_density:.3f})."
        )
    else:
        verdict = "Manual verification required"
        reason = (
            f"Visual difference is subtle or ambiguous (edge delta {edge_reduction:+.3f}, pixel MAE {mae:.3f}); "
            "supervisor review is required."
        )

    return {
        "verdict": verdict,
        "human_verification_required": True,
        "comparable": True,
        "lighting_or_angle_shift_detected": lighting_or_angle_shift,
        "reason": reason,
        "metrics": {
            "before_edge_density": round(b_edge_density, 4),
            "after_edge_density": round(a_edge_density, 4),
            "edge_density_reduction": edge_reduction,
            "brightness_delta": brightness_delta,
            "histogram_correlation": hist_corr,
            "normalized_mae": mae,
        },
        "caveats": caveats,
    }
