from __future__ import annotations

import re
from typing import Any


CAUSE_CATEGORIES = [
    "plastic_waste",
    "organic_waste",
    "silt_sediment",
    "construction_debris",
    "mixed_solid_waste",
    "structural_obstruction",
    "unknown_or_insufficient_evidence",
]

CAUSE_LABELS = {
    "plastic_waste": "Plastic waste",
    "organic_waste": "Organic waste, leaves and branches",
    "silt_sediment": "Silt, sediment, mud and sand",
    "construction_debris": "Construction debris",
    "mixed_solid_waste": "Mixed solid waste",
    "structural_obstruction": "Structural obstruction",
    "unknown_or_insufficient_evidence": "Unknown or insufficient evidence",
}

_KEYWORD_RULES: dict[str, list[str]] = {
    "plastic_waste": ["plastic", "polythene", "bag", "bags", "bottle", "bottles", "wrapper", "wrappers", "packaging", "pet"],
    "organic_waste": ["leaf", "leaves", "branch", "branches", "twig", "twigs", "vegetable", "organic", "foliage", "tree", "grass", "garden"],
    "silt_sediment": ["silt", "sediment", "mud", "sand", "sludge", "grit", "soil", "clay"],
    "construction_debris": ["cement", "concrete", "brick", "bricks", "rubble", "gravel", "mortar", "construction", "stone", "aggregate"],
    "structural_obstruction": ["collapse", "collapsed", "broken", "crack", "cracked", "caved", "root", "roots", "pipe damage", "bent grate", "structural"],
}


def classify_suspected_cause(
    reports: list[dict[str, Any]],
    maintenance_notes: list[str],
    photo_inspections: list[dict[str, Any]],
    sensor_blockage_detected: bool,
) -> dict[str, Any]:
    """
    Determine suspected blockage material/cause strictly from qualitative reports,
    descriptions, maintenance notes, and basic photo cues.

    CRITICAL RULE: Sensor telemetry (water level, flow rate, turbidity) alone NEVER
    proves which material is blocking a drain.
    """
    user_selected_categories = sorted(
        {r.get("issue_type", "") for r in reports if r.get("issue_type")}
    )

    text_chunks = [
        *(r.get("description", "") for r in reports),
        *(n for n in maintenance_notes if n),
    ]
    combined_text = " ".join(text_chunks).lower()

    matched_causes: dict[str, list[str]] = {}
    for cause, keywords in _KEYWORD_RULES.items():
        hits = [kw for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", combined_text)]
        if hits:
            matched_causes[cause] = hits

    # Also inspect explicit user-selected issue_type when structural_damage is selected
    if "structural_damage" in user_selected_categories and "structural_obstruction" not in matched_causes:
        matched_causes["structural_obstruction"] = ["user_selected:structural_damage"]

    # Distinguish actual OpenCV image inspection cues (brightness/edge/color descriptors)
    image_cues: list[str] = []
    for idx, insp in enumerate(photo_inspections, start=1):
        if insp.get("readable"):
            image_cues.append(
                f"Photo #{idx} pixel check: edge density {insp['edge_density']:.2f}, "
                f"mean brightness {insp['mean_brightness']:.0f}/255, "
                f"dominant tone '{insp['dominant_tone']}' (basic OpenCV check, not material AI)."
            )

    if len(matched_causes) >= 2:
        # Multiple distinct waste materials mentioned -> mixed solid waste unless structural is sole physical cause
        non_structural = [c for c in matched_causes if c != "structural_obstruction"]
        if len(non_structural) >= 2:
            suspected = "mixed_solid_waste"
        else:
            suspected = next(iter(matched_causes))
        confidence_note = (
            "Multiple material keywords observed in citizen/field descriptions; classified as mixed solid waste."
            if suspected == "mixed_solid_waste"
            else "Matched text and field observation evidence."
        )
    elif len(matched_causes) == 1:
        suspected = next(iter(matched_causes))
        confidence_note = "Supported by explicit keywords in citizen report descriptions or maintenance field notes."
    else:
        suspected = "unknown_or_insufficient_evidence"
        if sensor_blockage_detected:
            confidence_note = (
                "Sensor readings indicate hydraulic blockage, but telemetry alone cannot prove which material "
                "is blocking the drain. Physical inspection or descriptive photo report is required."
            )
        elif reports:
            confidence_note = (
                "Citizen report(s) describe waterlogging/overflow without specifying blocking material; "
                "physical inspection needed to identify material."
            )
        else:
            confidence_note = "No descriptive field reports or inspection notes available to identify blockage material."

    return {
        "category": suspected,
        "label": CAUSE_LABELS[suspected],
        "user_selected_categories": user_selected_categories,
        "text_evidence_matches": matched_causes,
        "image_analysis_cues": image_cues,
        "sensor_only_limitation": (
            "Sensor telemetry alone never proves blocking material; material attribution requires field notes or visual inspection."
        ),
        "explanation": confidence_note,
    }
