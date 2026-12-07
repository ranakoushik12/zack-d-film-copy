"""Character Action & Pose Planner.

Translates semantic action, physical state, emotional context, and target
environment into structured Blender rig poses, spatial placement, facial
expression shape keys, eye states, and body animation presets.
"""
from __future__ import annotations

from typing import Any


POSE_PRESETS: dict[str, dict[str, Any]] = {
    "sleeping_back": {
        "stance": "lying_supine",
        "posture_mode": "horizontal_bed",
        "eyes_closed": True,
        "expression": "relaxed",
        "animation_preset": "sleep_breathing",
        "requires_prop": "bed_setup",
        "blanket_covered": True,
        "description": "Lying flat on back on bed with relaxed limbs, eyes closed, and gentle chest breathing.",
    },
    "sleeping_side": {
        "stance": "lying_lateral",
        "posture_mode": "horizontal_bed_side",
        "eyes_closed": True,
        "expression": "relaxed",
        "animation_preset": "sleep_breathing",
        "requires_prop": "bed_setup",
        "blanket_covered": True,
        "description": "Curled on side on mattress with head resting on pillow and eyes closed.",
    },
    "lying_back": {
        "stance": "lying_supine",
        "posture_mode": "horizontal_bed",
        "eyes_closed": False,
        "expression": "neutral",
        "animation_preset": "calm_idle",
        "requires_prop": "bed_setup",
        "blanket_covered": True,
        "description": "Awake while lying back on bed.",
    },
    "standing": {
        "stance": "upright",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "neutral",
        "animation_preset": "subtle_sway",
        "description": "Balanced upright standing stance.",
    },
    "sitting": {
        "stance": "seated",
        "posture_mode": "seated_chair",
        "eyes_closed": False,
        "expression": "neutral",
        "animation_preset": "seated_idle",
        "description": "Seated naturally with bent hips and knees.",
    },
    "walking": {
        "stance": "locomotion",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "focused",
        "animation_preset": "walk_cycle",
        "description": "Forward walking stride with alternating arm and leg swing.",
    },
    "running": {
        "stance": "locomotion_fast",
        "posture_mode": "standing_lean",
        "eyes_closed": False,
        "expression": "determined",
        "animation_preset": "run_cycle",
        "description": "Fast forward running motion with strong arm pump and knee drive.",
    },
    "falling": {
        "stance": "airborne_fall",
        "posture_mode": "tilted_airborne",
        "eyes_closed": False,
        "expression": "surprised",
        "animation_preset": "freefall_flail",
        "description": "Falling mid-air posture with raised arms and bent knees.",
    },
    "jumping": {
        "stance": "airborne_jump",
        "posture_mode": "airborne_vertical",
        "eyes_closed": False,
        "expression": "energetic",
        "animation_preset": "jump_arc",
        "description": "Upward jump trajectory with extended torso and lifted arms.",
    },
    "talking": {
        "stance": "upright_presenter",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "explaining",
        "animation_preset": "presenter_gesture",
        "description": "Expressive talking posture with hand gestures and jaw articulation.",
    },
    "pointing": {
        "stance": "upright_presenter",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "explaining",
        "animation_preset": "point_and_explain",
        "description": "Standing beside key subject, extending right arm to point while speaking.",
    },
    "holding": {
        "stance": "upright_hold",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "focused",
        "animation_preset": "two_hand_hold",
        "description": "Holding an object forward at chest height for inspection.",
    },
    "driving": {
        "stance": "seated_driver",
        "posture_mode": "seated_driver",
        "eyes_closed": False,
        "expression": "focused",
        "animation_preset": "steering_hands",
        "description": "Seated inside vehicle with hands gripping steering wheel.",
    },
    "looking_around": {
        "stance": "upright",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "curious",
        "animation_preset": "head_scan",
        "description": "Observant standing pose scanning left and right.",
    },
    "thinking": {
        "stance": "upright_contemplative",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "thoughtful",
        "animation_preset": "hand_to_chin",
        "description": "Thoughtful pose with hand raised near chin and slight head tilt.",
    },
    "reacting": {
        "stance": "upright_reactive",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "surprised",
        "animation_preset": "startled_recoil",
        "description": "Sudden emotional reaction posture with expressive face and chest recoil.",
    },
    "interacting": {
        "stance": "upright_reach",
        "posture_mode": "standing",
        "eyes_closed": False,
        "expression": "focused",
        "animation_preset": "reach_interact",
        "description": "Reaching out with hand toward target prop or workstation.",
    },
    "none": {
        "stance": "none",
        "posture_mode": "none",
        "eyes_closed": False,
        "expression": "none",
        "animation_preset": "none",
        "description": "No human character placed in scene (object/environment/microscopic focus).",
    },
}


def plan_character_pose(
    semantic: dict[str, Any],
    env_info: dict[str, Any],
    subject_info: dict[str, Any],
) -> dict[str, Any]:
    """Select the exact pose, placement, expression, and animation state."""
    sentence_low = (semantic.get("narration") or semantic.get("sentence") or "").lower()
    has_character = bool(semantic.get("has_character", True))
    action = str(semantic.get("action", "standing") or "standing").lower().strip()
    phys_state = str(semantic.get("physical_state_and_pose", "") or "").lower().strip()
    emotion = str(semantic.get("emotional_context", "neutral") or "neutral").lower().strip()
    env_key = str(env_info.get("environment_key", "modern_room") or "modern_room").lower()
    subject_key = str(subject_info.get("subject_key", "") or "").lower()

    # Determine whether a human rig should physically appear in this scene
    if not has_character and env_key not in ("bedroom", "car_interior", "airplane_cabin"):
        if subject_key in ("airplane", "car", "submarine", "neurons", "brain_cells", "spacecraft"):
            preset = dict(POSE_PRESETS["none"])
            return {
                "character_present": False,
                "pose_key": "none",
                **preset,
                "placement": {"location": [0.0, 0.0, 0.0], "rotation_deg": [0.0, 0.0, 0.0]},
            }

    pose_key = "standing"

    # Environment- & Action-enforced pose accuracy
    if env_key == "bedroom" or action in ("sleeping", "lying_on_bed") or "asleep" in sentence_low or "sleeping" in phys_state:
        if "side" in sentence_low:
            pose_key = "sleeping_side"
        elif action == "lying_on_bed" and "awake" in sentence_low:
            pose_key = "lying_back"
        else:
            pose_key = "sleeping_back"

    elif env_key == "car_interior" or action == "driving":
        pose_key = "driving"

    elif env_key == "airplane_cabin" and "sit" in sentence_low:
        pose_key = "sitting"

    elif subject_key in ("human_brain", "brain_activity") and has_character:
        pose_key = "pointing"

    elif action in POSE_PRESETS:
        pose_key = action

    elif phys_state in POSE_PRESETS:
        pose_key = phys_state

    preset = dict(POSE_PRESETS.get(pose_key, POSE_PRESETS["standing"]))

    # Emotion refinement (never open eyes during sleeping)
    if not preset["eyes_closed"]:
        if emotion in ("fear", "shock", "surprise", "panic", "tension", "alarmed"):
            preset["expression"] = "surprised"
        elif emotion in ("happy", "excited", "joy", "amazed"):
            preset["expression"] = "smile"
        elif emotion in ("sad", "worried", "concerned"):
            preset["expression"] = "frown"
        elif emotion in ("thoughtful", "curious"):
            preset["expression"] = "thoughtful"

    # Placement tailored to the chosen environment & subject
    if pose_key in ("sleeping_back", "sleeping_side", "lying_back") and env_key == "bedroom":
        # Bed extends along Y with headboard at +Y (1.05) and mattress top around Z=0.52.
        # Placing rig origin (feet z=0) at foot y=-0.88 rotated -90 deg around X puts
        # feet under blanket at foot of bed and head at y=+0.74 directly on the pillow!
        placement = {
            "location": [0.0, -0.88, 0.60],
            "rotation_deg": [-90.0, 0.0, 0.0],
        }
    elif pose_key == "pointing" and env_key in ("anatomical_brain", "anatomical_interior"):
        # Character stands on left (-X) gesturing toward floating 3D brain on right (+X)
        placement = {
            "location": [-0.36, 0.0, 0.0],
            "rotation_deg": [0.0, 0.0, -20.0],
        }
    elif pose_key == "driving" and env_key == "car_interior":
        placement = {
            "location": [-0.32, 0.15, 0.35],
            "rotation_deg": [0.0, 0.0, 0.0],
        }
    elif env_key == "airplane_cabin":
        placement = {
            "location": [-0.28, 0.0, 0.42],
            "rotation_deg": [0.0, 0.0, 0.0],
        }
    else:
        placement = {
            "location": [0.0, 0.0, 0.0],
            "rotation_deg": [0.0, 0.0, 0.0],
        }

    return {
        "character_present": pose_key != "none",
        "pose_key": pose_key,
        **preset,
        "placement": placement,
    }
