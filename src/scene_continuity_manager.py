"""Scene Continuity Manager (Module 6).

Tracks character identity & wardrobe, persistent props, environment
persistence across consecutive sentences in the same location, lighting
continuity, and progressive shot transitions.
"""
from __future__ import annotations

from typing import Any


DEFAULT_CHARACTER_PROFILE = {
    "character_id": "hero_lead",
    "rig_asset": "assets/characters/hero_character.blend",
    "clothing_palette": {
        "jacket": "#2c4c7c",
        "shirt": "#dde5f0",
        "pants": "#222936",
        "skin": "#d6a485",
    },
}


def apply_scene_continuity(scene_plans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Enforce visual continuity and progressive shot transitions across scenes."""
    if not scene_plans:
        return []

    updated: list[dict[str, Any]] = []
    active_env = ""
    active_lighting = ""
    persistent_props: list[str] = []

    for idx, plan in enumerate(scene_plans):
        env_key = plan.get("environment", "modern_room")
        loc_hint = plan.get("semantic", {}).get("location", "unknown")
        prev = updated[-1] if updated else None

        # Maintain environment & lighting continuity when narration stays in the same setting
        if prev and loc_hint in ("unknown", "same", "") and env_key == "modern_room":
            if prev.get("environment") not in ("microscopic_neural", "anatomical_brain"):
                env_key = prev["environment"]
                plan["environment"] = env_key
                plan["lighting"] = prev.get("lighting", plan.get("lighting"))

        # Maintain consistent character appearance across the story
        plan["character_profile"] = dict(DEFAULT_CHARACTER_PROFILE)

        # Carry over key persistent vehicle/world objects if environment didn't change
        same_location = bool(prev and prev.get("environment") == env_key)
        if same_location:
            for obj_name in persistent_props:
                if obj_name not in plan.get("required_objects", []):
                    plan.setdefault("continuity_objects", []).append(obj_name)
        else:
            persistent_props = list(plan.get("required_objects", []))

        # Logical transition selection between previous scene and current scene
        prev_scale = prev.get("visual_scale", "full_environment") if prev else "full_environment"
        cur_scale = plan.get("visual_scale", "full_environment")
        if prev is None:
            transition = "fade_in"
        elif same_location and prev.get("environment") == env_key:
            transition = "continuous_camera_move"
        elif prev_scale == "full_environment" and cur_scale == "microscopic":
            # Signal progressive zoom transition (character -> head/macro -> micro)
            transition = "progressive_zoom_bridge"
            plan["transition_bridge_required"] = True
            plan.setdefault("visual_subject", {}).setdefault(
                "progressive_hierarchy",
                ["human_character", "head_closeup", "human_brain", plan.get("main_subject", "neurons")],
            )
        elif prev_scale != cur_scale:
            transition = "smooth_dissolve"
        else:
            transition = "match_cut"

        plan["transition"] = transition
        plan["continuity"] = {
            "scene_index": idx,
            "same_location_as_previous": same_location,
            "character_id": DEFAULT_CHARACTER_PROFILE["character_id"],
            "lighting_consistent": bool(prev and plan.get("lighting") == active_lighting),
            "persistent_objects": list(dict.fromkeys(plan.get("required_objects", []) + plan.get("continuity_objects", []))),
        }

        active_env = env_key
        active_lighting = plan.get("lighting", active_lighting)
        updated.append(plan)

    return updated
