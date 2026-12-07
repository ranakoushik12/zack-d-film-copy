"""Intelligent Context-Aware Camera Director Planner.

Selects primary shots, secondary progression cuts, focal targets, and
camera motion types based on story meaning rather than random motion.
"""
from __future__ import annotations

from typing import Any


SUPPORTED_SHOT_TYPES = (
    "establishing_wide",
    "medium",
    "closeup",
    "extreme_closeup",
    "macro",
    "tracking",
    "orbit",
    "over_the_shoulder",
    "pov",
    "smooth_zoom",
)


def plan_camera_direction(
    semantic: dict[str, Any],
    env_info: dict[str, Any],
    subject_info: dict[str, Any],
    pose_info: dict[str, Any],
    prev_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a meaningful multi-shot or progressive camera blueprint."""
    env_key = str(env_info.get("environment_key", "modern_room"))
    subject_key = str(subject_info.get("subject_key", "human_character"))
    pose_key = str(pose_info.get("pose_key", "standing"))
    char_present = bool(pose_info.get("character_present", True))
    scale = str(subject_info.get("visual_scale", "full_environment"))

    # 1. Bedroom / Sleeping: Establishing wide bedroom -> approach bed -> close-up sleeping face
    if env_key == "bedroom" and pose_key in ("sleeping_back", "sleeping_side", "lying_back"):
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "smooth_zoom",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 0.45],
                    "location": [1.85, -2.55, 1.85],
                    "target": [0.0, 0.05, 0.68],
                    "focal_mm": 28.0,
                    "description": "Wide bedroom shot establishing the bed, lamp, night window, and sleeper.",
                },
                {
                    "shot_type": "medium",
                    "progress_range": [0.45, 0.78],
                    "location": [1.15, -1.35, 1.38],
                    "target": [0.0, 0.28, 0.64],
                    "focal_mm": 35.0,
                    "description": "Smooth dolly toward the bed and blanket-covered sleeper.",
                },
                {
                    "shot_type": "closeup",
                    "progress_range": [0.78, 1.0],
                    "location": [0.58, 0.05, 1.18],
                    "target": [0.0, 0.72, 0.65],
                    "focal_mm": 45.0,
                    "description": "Intimate close-up framing the sleeping face with eyes closed on the pillow.",
                },
            ],
            "focus_subject": "sleeping_character_on_bed",
        }

    # 2. Anatomical Brain / Brain Activity with presenter or solo
    if subject_key in ("human_brain", "brain_activity"):
        if char_present:
            return {
                "primary_shot": "medium",
                "camera_movement": "smooth_zoom",
                "shot_sequence": [
                    {
                        "shot_type": "medium",
                        "progress_range": [0.0, 0.55],
                        "location": [0.0, -3.65, 1.38],
                        "target": [0.0, 0.0, 1.15],
                        "focal_mm": 26.0,
                        "description": "Medium presenter framing showing character and anatomical brain side by side.",
                    },
                    {
                        "shot_type": "closeup",
                        "progress_range": [0.55, 1.0],
                        "location": [0.36, -1.75, 1.32],
                        "target": [0.36, 0.0, 1.24],
                        "focal_mm": 46.0,
                        "description": "Smooth push-in to examine folded hemispheres, cerebellum, and brainstem.",
                    },
                ],
                "focus_subject": subject_key,
            }
        return {
            "primary_shot": "closeup",
            "camera_movement": "orbit",
            "shot_sequence": [
                {
                    "shot_type": "closeup",
                    "progress_range": [0.0, 1.0],
                    "location": [0.0, -1.65, 1.25],
                    "target": [0.0, 0.0, 1.15],
                    "focal_mm": 45.0,
                    "description": "Orbiting inspection around the 3D anatomical brain.",
                }
            ],
            "focus_subject": subject_key,
        }

    # 3. Microscopic Neurons / Brain Cells
    if scale == "microscopic" or subject_key in ("neurons", "brain_cells"):
        return {
            "primary_shot": "macro",
            "camera_movement": "smooth_zoom",
            "shot_sequence": [
                {
                    "shot_type": "macro",
                    "progress_range": [0.0, 1.0],
                    "location": [0.25, -2.10, 1.15],
                    "target": [0.0, 0.0, 1.05],
                    "focal_mm": 65.0,
                    "description": "Macro glide toward soma and synaptic signal pathway.",
                }
            ],
            "focus_subject": subject_key,
        }

    # 4. Airplane flying in Outdoor Sky
    if subject_key == "airplane" and env_key == "outdoor_sky":
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "tracking",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 0.45],
                    "location": [5.2, -6.2, 3.8],
                    "target": [0.0, -0.1, 2.8],
                    "focal_mm": 24.0,
                    "description": "Wide sky shot showing the aircraft flying amidst open clouds.",
                },
                {
                    "shot_type": "tracking",
                    "progress_range": [0.45, 1.0],
                    "location": [4.9, -4.8, 3.5],
                    "target": [0.0, 0.35, 2.8],
                    "focal_mm": 24.0,
                    "description": "Aerial tracking shot gliding alongside the flying airplane.",
                },
            ],
            "focus_subject": "airplane_in_flight",
        }

    # 5. Airplane on Runway
    if subject_key == "airplane" and env_key == "runway_airport":
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "orbit",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 1.0],
                    "location": [4.5, -5.5, 1.85],
                    "target": [0.0, 0.0, 1.1],
                    "focal_mm": 28.0,
                    "description": "Wide ground-level aviation framing along the runway.",
                }
            ],
            "focus_subject": "airplane_on_runway",
        }

    # 6. Car Parked in Garage
    if subject_key == "car" and env_key == "garage":
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "orbit",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 0.55],
                    "location": [3.15, -4.65, 1.65],
                    "target": [0.0, 0.2, 0.65],
                    "focal_mm": 24.0,
                    "description": "Establishing garage shot showing the parked car, workbench, and roll-up door.",
                },
                {
                    "shot_type": "medium",
                    "progress_range": [0.55, 1.0],
                    "location": [2.65, -3.85, 1.35],
                    "target": [0.0, 0.2, 0.65],
                    "focal_mm": 26.0,
                    "description": "Three-quarter front showcase of the parked car.",
                },
            ],
            "focus_subject": "parked_car",
        }

    # 7. Car Driving on Highway / City Street
    if subject_key == "car" and env_key in ("highway", "city_street"):
        return {
            "primary_shot": "tracking",
            "camera_movement": "tracking",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 0.4],
                    "location": [3.55, -5.1, 1.85],
                    "target": [0.0, 0.2, 0.65],
                    "focal_mm": 24.0,
                    "description": "Wide road perspective establishing highway lanes and moving traffic.",
                },
                {
                    "shot_type": "tracking",
                    "progress_range": [0.4, 1.0],
                    "location": [3.15, -4.45, 1.42],
                    "target": [0.0, 0.4, 0.65],
                    "focal_mm": 25.0,
                    "description": "Low dynamic tracking shot pacing alongside the moving car.",
                },
            ],
            "focus_subject": "moving_car",
        }

    # 8. Car Interior POV / Over-the-shoulder
    if env_key == "car_interior":
        return {
            "primary_shot": "over_the_shoulder",
            "camera_movement": "smooth_zoom",
            "shot_sequence": [
                {
                    "shot_type": "over_the_shoulder",
                    "progress_range": [0.0, 1.0],
                    "location": [0.22, -1.15, 1.15],
                    "target": [-0.25, 0.5, 0.92],
                    "focal_mm": 28.0,
                    "description": "Inside vehicle cabin looking over driver toward steering wheel and road.",
                }
            ],
            "focus_subject": "driver_and_dashboard",
        }

    # 8b. Airplane Cabin Interior framing passenger looking toward right window / bleed hole
    if env_key == "airplane_cabin":
        sent_low = (semantic.get("narration") or semantic.get("sentence") or "").lower()
        if any(k in sent_low for k in ("middle pane", "outer pane", "sealed", "protect every passenger")):
            return {
                "primary_shot": "closeup",
                "camera_movement": "smooth_zoom",
                "shot_sequence": [
                    {
                        "shot_type": "closeup",
                        "progress_range": [0.0, 1.0],
                        "location": [0.18, -0.45, 1.24],
                        "target": [1.00, 0.22, 1.08],
                        "focal_mm": 34.0,
                        "description": "Unobstructed close-up onto the triple-pane cabin window and bleed hole.",
                    }
                ],
                "focus_subject": "cabin_window_bleed_hole",
            }
        return {
            "primary_shot": "medium",
            "camera_movement": "smooth_zoom",
            "shot_sequence": [
                {
                    "shot_type": "medium",
                    "progress_range": [0.0, 1.0],
                    "location": [-0.72, -1.08, 1.38],
                    "target": [0.42, 0.22, 1.08],
                    "focal_mm": 28.0,
                    "description": "Aisle framing looking past passenger toward the cabin window and bleed hole.",
                }
            ],
            "focus_subject": "cabin_window_and_passenger",
        }

    # 9. Underwater / Ocean / Space / Cabin / Default Human Presenter
    if env_key == "ocean_underwater":
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "tracking",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 1.0],
                    "location": [3.5, -5.0, 1.6],
                    "target": [0.0, 0.0, 1.1],
                    "focal_mm": 26.0,
                    "description": "Wide underwater shot tracking the submerged vessel.",
                }
            ],
            "focus_subject": subject_key,
        }

    if env_key == "space_cosmos":
        return {
            "primary_shot": "establishing_wide",
            "camera_movement": "orbit",
            "shot_sequence": [
                {
                    "shot_type": "establishing_wide",
                    "progress_range": [0.0, 1.0],
                    "location": [2.4, -4.4, 1.75],
                    "target": [0.0, 0.0, 1.1],
                    "focal_mm": 28.0,
                    "description": "Deep space wide orbital view.",
                }
            ],
            "focus_subject": subject_key,
        }

    # Default character-centered framing
    is_reactive = pose_key in ("reacting", "thinking", "talking")
    primary = "closeup" if (is_reactive and prev_plan and prev_plan.get("camera_direction", {}).get("primary_shot") == "medium") else "medium"
    loc = [0.22, -2.05, 1.48] if primary == "closeup" else [0.45, -2.75, 1.45]
    return {
        "primary_shot": primary,
        "camera_movement": "smooth_zoom",
        "shot_sequence": [
            {
                "shot_type": primary,
                "progress_range": [0.0, 1.0],
                "location": loc,
                "target": [0.0, 0.0, 1.25],
                "focal_mm": 38.0 if primary == "closeup" else 32.0,
                "description": f"{primary} framing focused on the character performing '{pose_key}'.",
            }
        ],
        "focus_subject": subject_key,
    }
