"""Scene Context Engine & Asset Inventory Manager (Modules 7 & 8).

Combines semantic analysis, subject selection, environment selection,
pose planning, camera direction, and continuity management into a unified
structured scene plan JSON (`output/scene_plan.json`) ready for Blender
or lightweight preview rendering. Checks local model assets (`GLB/GLTF/FBX/OBJ`)
before invoking procedural builders and never substitutes unrelated assets.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from src.camera_director import plan_camera_direction
from src.character_pose_planner import plan_character_pose
from src.config_loader import PROJECT_ROOT
from src.environment_selector import select_environment
from src.scene_continuity_manager import apply_scene_continuity
from src.semantic_script_analyzer import analyze_sentence_semantics
from src.visual_subject_selector import select_visual_subject


ASSETS_DIR = PROJECT_ROOT / "assets"
MODELS_DIR = ASSETS_DIR / "models"
HERO_BLEND_PATH = ASSETS_DIR / "characters" / "hero_character.blend"
OUTPUT_DIR = PROJECT_ROOT / "output"
SCENE_PLAN_PATH = OUTPUT_DIR / "scene_plan.json"
SUPPORTED_MODEL_EXTS = (".glb", ".gltf", ".fbx", ".obj")


def split_script_sentences(script_text: str) -> list[str]:
    """Split a script string into non-empty clean narration sentences."""
    lines = [ln.strip() for ln in script_text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    sentences: list[str] = []
    for ln in lines:
        parts = re.split(r"(?<=[.!?])\s+", ln)
        for p in parts:
            cleaned = p.strip()
            if cleaned:
                sentences.append(cleaned)
    return sentences


def resolve_required_assets(
    subject_info: dict[str, Any],
    env_info: dict[str, Any],
    pose_info: dict[str, Any],
    objects: list[str],
) -> list[dict[str, Any]]:
    """Inventory required 3D assets (reusing existing files or declaring exact procedural builder).

    Never substitutes an unrelated asset merely because one exists.
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    existing_models = {
        p.name.lower(): p
        for p in MODELS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_MODEL_EXTS
    }

    resolved: list[dict[str, Any]] = []

    # 1. Character rig if character is present
    if pose_info.get("character_present", False):
        resolved.append({
            "asset_role": "main_character",
            "asset_name": "hero_character",
            "source_type": "blend_rig" if HERO_BLEND_PATH.exists() else "procedural_rig",
            "path": str(HERO_BLEND_PATH),
            "exists": HERO_BLEND_PATH.exists(),
            "pose": pose_info.get("pose_key", "standing"),
            "verified_match": True,
        })

    # 2. Primary visual subject asset
    subj_key = subject_info.get("subject_key", "")
    if subj_key and subj_key != "human_character":
        matched_file = None
        for alias in subject_info.get("model_aliases", []):
            if alias.lower() in existing_models:
                matched_file = existing_models[alias.lower()]
                break
        resolved.append({
            "asset_role": "primary_visual_subject",
            "asset_name": subj_key,
            "source_type": "imported_model" if matched_file else subject_info.get("asset_type", "procedural_mesh"),
            "builder": subject_info.get("procedural_builder", "spawn_generic_prop"),
            "path": str(matched_file) if matched_file else f"procedural://{subject_info.get('procedural_builder', subj_key)}",
            "exists": True,
            "verified_match": True,
        })

    # 3. Supporting environment & explicit sentence objects
    seen_names = {subj_key, "human_character"}
    for obj_name in objects:
        if not obj_name or obj_name in seen_names:
            continue
        seen_names.add(obj_name)
        matched = None
        for ext in SUPPORTED_MODEL_EXTS:
            cand = f"{obj_name}{ext}".lower()
            if cand in existing_models:
                matched = existing_models[cand]
                break
        resolved.append({
            "asset_role": "scene_object",
            "asset_name": obj_name,
            "source_type": "imported_model" if matched else "procedural_or_environment_mesh",
            "path": str(matched) if matched else f"procedural://{obj_name}",
            "exists": True,
            "verified_match": True,
        })

    return resolved


def build_scene_plan_for_sentence(
    sentence: str,
    scene_id: int = 1,
    topic: str = "",
    style_mode: str = "zack_d_films",
    prev_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a full structured scene plan dictionary for a single sentence."""
    prev_sem = (prev_plan or {}).get("semantic")
    prev_subj = (prev_plan or {}).get("visual_subject")
    prev_env = (prev_plan or {}).get("environment_profile")

    semantic = analyze_sentence_semantics(sentence, topic=topic, style_mode=style_mode, prev_context=prev_sem)
    subject_info = select_visual_subject(semantic, prev_subject=prev_subj)
    env_info = select_environment(semantic, subject_info, prev_env=prev_env)
    pose_info = plan_character_pose(semantic, env_info, subject_info)
    cam_info = plan_camera_direction(semantic, env_info, subject_info, pose_info, prev_plan=prev_plan)

    # Combine environment-implied objects and sentence-extracted objects without duplicates
    req_objects = list(dict.fromkeys(list(semantic.get("objects", [])) + list(env_info.get("required_env_objects", []))))

    # Normalize airplane altitude rule & car grounding placement hints
    subj_key = subject_info.get("subject_key", "")
    object_placements: dict[str, dict[str, Any]] = {}
    if subj_key == "airplane":
        if env_info["environment_key"] == "outdoor_sky":
            object_placements["airplane"] = {"location": [0.0, 0.0, 2.8], "state": "flying_in_air"}
        else:
            object_placements["airplane"] = {"location": [0.0, 0.0, 0.0], "state": "grounded_runway"}
    elif subj_key == "car":
        if env_info["environment_key"] == "garage":
            object_placements["car"] = {"location": [0.0, 0.25, 0.0], "state": "parked_grounded"}
        elif env_info["environment_key"] in ("highway", "city_street"):
            object_placements["car"] = {"location": [0.0, 0.0, 0.0], "state": "driving_moving"}
    elif subj_key in ("human_brain", "brain_activity"):
        x_off = 0.36 if pose_info.get("character_present") else 0.0
        z_off = 1.24 if pose_info.get("character_present") else 1.15
        object_placements[subj_key] = {"location": [x_off, 0.0, z_off], "state": subject_info.get("activity_mode", "none")}
    elif subj_key in ("neurons", "brain_cells"):
        object_placements[subj_key] = {"location": [0.0, 0.0, 1.05], "state": "microscopic_active"}
    elif subj_key == "submarine":
        object_placements["submarine"] = {"location": [0.0, 0.0, 1.1], "state": "submerged"}

    required_assets = resolve_required_assets(subject_info, env_info, pose_info, req_objects)

    return {
        "scene_id": scene_id,
        "narration_sentence": sentence,
        "main_subject": subject_info.get("subject_key", semantic.get("main_subject")),
        "secondary_subjects": semantic.get("secondary_subjects", []),
        "action": semantic.get("action", "standing"),
        "character_pose": pose_info.get("pose_key", "standing"),
        "pose_details": pose_info,
        "environment": env_info["environment_key"],
        "environment_profile": env_info,
        "required_objects": req_objects,
        "object_placements": object_placements,
        "visual_scale": subject_info.get("visual_scale", "full_environment"),
        "visual_subject": subject_info,
        "camera_shot": cam_info["primary_shot"],
        "camera_movement": cam_info["camera_movement"],
        "camera_direction": cam_info,
        "lighting": env_info["lighting"],
        "animation": pose_info.get("animation_preset", "none"),
        "transition": "match_cut",
        "required_3d_assets": required_assets,
        "semantic": semantic,
    }


def generate_full_scene_plan(
    sentences: list[str] | str,
    topic: str = "",
    style_mode: str = "zack_d_films",
    save_path: Path | None = None,
) -> dict[str, Any]:
    """Build complete multi-scene structured plan with continuity and save to JSON."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sentence_list = split_script_sentences(sentences) if isinstance(sentences, str) else [s.strip() for s in sentences if s.strip()]

    raw_plans: list[dict[str, Any]] = []
    prev_plan: dict[str, Any] | None = None
    for idx, sent in enumerate(sentence_list, start=1):
        plan = build_scene_plan_for_sentence(sent, scene_id=idx, topic=topic, style_mode=style_mode, prev_plan=prev_plan)
        raw_plans.append(plan)
        prev_plan = plan

    final_plans = apply_scene_continuity(raw_plans)
    payload = {
        "project": "3D_STORY_STUDIO",
        "topic": topic,
        "style_mode": style_mode,
        "scene_count": len(final_plans),
        "scenes": final_plans,
    }

    target = save_path or SCENE_PLAN_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def plan_pipeline_scenes(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate and save scene_plan.json from the synchronized pipeline script."""
    source_path = OUTPUT_DIR / "scene_timings.json"
    if not source_path.exists():
        source_path = OUTPUT_DIR / "script_data.json"
    if not source_path.exists():
        return generate_full_scene_plan([], topic=(cfg or {}).get("video_topic", ""))

    data = json.loads(source_path.read_text(encoding="utf-8"))
    topic = str((cfg or {}).get("video_topic", "") or data.get("topic", ""))
    style_mode = str((cfg or {}).get("style_mode", "zack_d_films"))
    sentences = [
        str(sc.get("narration") or sc.get("text") or sc.get("visual_description") or "").strip()
        for sc in data.get("scenes", [])
    ]
    return generate_full_scene_plan(sentences, topic=topic, style_mode=style_mode)


def enrich_scene_with_context_plan(scene: dict[str, Any], scene_number: int) -> dict[str, Any]:
    """Overlay validated scene_plan.json context fields onto a scene build/animate spec.

    Preserves legacy specialized ear-popping cutaway shots when narration explicitly references ears/eardrums.
    """
    narration_low = str(scene.get("narration", "") or "").lower()
    if re.search(r"\b(ear|ears|eardrum|eustachian|yawn|yawning)\b", narration_low):
        return scene

    if not SCENE_PLAN_PATH.exists():
        return scene

    try:
        plan_data = json.loads(SCENE_PLAN_PATH.read_text(encoding="utf-8"))
        planned_scenes = plan_data.get("scenes", [])
    except Exception:
        return scene

    matched = next((p for p in planned_scenes if int(p.get("scene_id", 0)) == int(scene_number)), None)
    if matched is None and 1 <= int(scene_number) <= len(planned_scenes):
        matched = planned_scenes[int(scene_number) - 1]
    if not matched:
        return scene

    merged = dict(scene)
    for key in (
        "environment",
        "main_subject",
        "character_pose",
        "pose_details",
        "object_placements",
        "camera_shot",
        "camera_movement",
        "camera_direction",
        "required_3d_assets",
        "visual_scale",
        "lighting",
    ):
        if key in matched:
            merged[key] = matched[key]
    return merged
