"""Pre-Render Visual Scene Validation Engine (Module 9).

Audits every planned scene BEFORE Blender rendering starts, checking:
1. Does the visual actually represent the narration?
2. Is the correct subject visible (e.g. brain vs neurons separation)?
3. Is the character performing the correct action/pose (e.g. lying when sleeping)?
4. Is the environment appropriate (e.g. bedroom for sleep, sky for flying jet, garage for parked car)?
5. Are objects placed logically (grounded at z=0 vs airborne in sky)?
6. Is the camera targeting the important visual subject?
7. Do transitions avoid unlinked macroscopic -> microscopic jumps?

Flags defects and applies automatic remediation where possible, writing
`output/scene_validation_report.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT


OUTPUT_DIR = PROJECT_ROOT / "output"
VALIDATION_REPORT_PATH = OUTPUT_DIR / "scene_validation_report.json"


def validate_scene_plan_entry(plan: dict[str, Any], prev_plan: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate a single scene plan and auto-correct flaggable semantic/spatial flaws."""
    issues: list[dict[str, str]] = []
    corrections: list[str] = []

    sentence_low = str(plan.get("narration_sentence", "")).lower()
    env = str(plan.get("environment", ""))
    pose = str(plan.get("character_pose", ""))
    pose_details = plan.get("pose_details", {})
    main_subj = str(plan.get("main_subject", ""))
    scale = str(plan.get("visual_scale", ""))
    placements = plan.get("object_placements", {})
    cam_dir = plan.get("camera_direction", {})

    # Check 1: Sleeping narration vs bedroom + lying pose + closed eyes
    if any(k in sentence_low for k in ("asleep", "sleeping", "sleep")):
        if env != "bedroom":
            issues.append({"rule": "sleep_environment", "severity": "error", "message": f"Expected 'bedroom', got '{env}'."})
            plan["environment"] = "bedroom"
            plan.setdefault("environment_profile", {})["blender_env"] = "bedroom"
            corrections.append("Switched environment to 'bedroom'.")
        if pose not in ("sleeping_back", "sleeping_side", "lying_back"):
            issues.append({"rule": "sleep_pose", "severity": "error", "message": f"Sleeping requires lying pose, got '{pose}'."})
            plan["character_pose"] = "sleeping_back"
            pose_details["pose_key"] = "sleeping_back"
            pose_details["posture_mode"] = "horizontal_bed"
            pose_details["eyes_closed"] = True
            corrections.append("Corrected character pose to 'sleeping_back' with eyes closed.")
        if not pose_details.get("eyes_closed", False):
            issues.append({"rule": "sleep_eyes_closed", "severity": "warning", "message": "Character sleeping must have closed eyes."})
            pose_details["eyes_closed"] = True
            corrections.append("Set eyes_closed=True for sleeping pose.")

    # Check 2: Brain vs Neurons vs Brain Cells strict separation
    if "brain" in sentence_low and not any(k in sentence_low for k in ("neuron", "cell", "axon", "dendrite", "synapse")):
        if scale == "microscopic" or main_subj in ("neurons", "brain_cells"):
            issues.append({"rule": "subject_accuracy_brain", "severity": "error", "message": "Replaced anatomical brain with microscopic neurons/cells without narration requesting microscopic scale."})
            plan["main_subject"] = "human_brain"
            plan["visual_scale"] = "anatomical"
            plan["environment"] = "anatomical_brain"
            corrections.append("Restored anatomical 'human_brain' subject and 'anatomical_brain' environment.")

    # Check 3: Airplane flying -> sky environment + positive altitude
    if any(k in sentence_low for k in ("airplane", "aeroplane", "aircraft")) and any(k in sentence_low for k in ("fly", "flying", "sky", "air", "clouds")):
        if env != "outdoor_sky":
            issues.append({"rule": "airplane_sky_env", "severity": "error", "message": f"Flying airplane must be in 'outdoor_sky', got '{env}'."})
            plan["environment"] = "outdoor_sky"
            corrections.append("Switched environment to 'outdoor_sky'.")
        plane_loc = placements.get("airplane", {}).get("location", [0.0, 0.0, 2.8])
        if plane_loc[2] <= 0.5:
            issues.append({"rule": "airplane_altitude", "severity": "error", "message": "Flying airplane z-altitude must be airborne (> 0.5m)."})
            placements.setdefault("airplane", {})["location"] = [0.0, 0.0, 2.8]
            placements["airplane"]["state"] = "flying_in_air"
            corrections.append("Lifted airplane placement to airborne z=2.8m.")

    # Check 4: Car garage vs highway grounding
    if "car" in sentence_low:
        if "garage" in sentence_low and env != "garage":
            issues.append({"rule": "car_garage_env", "severity": "error", "message": f"Car parked in garage requires 'garage', got '{env}'."})
            plan["environment"] = "garage"
            corrections.append("Switched environment to 'garage'.")
        elif any(k in sentence_low for k in ("highway", "driving")) and env not in ("highway", "city_street", "car_interior"):
            issues.append({"rule": "car_highway_env", "severity": "error", "message": f"Driving car requires road environment, got '{env}'."})
            plan["environment"] = "highway"
            corrections.append("Switched environment to 'highway'.")
        car_loc = placements.get("car", {}).get("location", [0.0, 0.0, 0.0])
        if car_loc[2] != 0.0:
            issues.append({"rule": "car_grounding", "severity": "warning", "message": f"Car must be grounded on floor/road z=0, got z={car_loc[2]}."})
            placements.setdefault("car", {})["location"] = [car_loc[0], car_loc[1], 0.0]
            corrections.append("Grounded car at z=0.0.")

    # Check 5: Camera target must exist and shot_sequence must be non-empty
    shots = cam_dir.get("shot_sequence", [])
    if not shots or not cam_dir.get("focus_subject"):
        issues.append({"rule": "camera_target_missing", "severity": "error", "message": "Camera direction is missing target or shot_sequence."})

    # Check 6: Unlinked microscopic jump check
    if prev_plan and plan.get("visual_scale") == "microscopic" and prev_plan.get("visual_scale") == "full_environment":
        hierarchy = plan.get("visual_subject", {}).get("progressive_hierarchy", [])
        if len(hierarchy) < 3:
            issues.append({"rule": "transition_coherence", "severity": "warning", "message": "Abrupt macro-to-microscopic jump lacks progressive bridge."})

    # Check 7: Required assets must all match verified role
    for asset in plan.get("required_3d_assets", []):
        if not asset.get("verified_match", False):
            issues.append({"rule": "asset_match", "severity": "error", "message": f"Asset '{asset.get('asset_name')}' failed semantic match."})

    has_unresolved_error = any(i["severity"] == "error" for i in issues) and not corrections
    status = "REVISED_PASS" if (issues and corrections and not has_unresolved_error) else ("FAIL" if has_unresolved_error else "PASS")

    return {
        "scene_id": plan.get("scene_id"),
        "narration_sentence": plan.get("narration_sentence"),
        "status": status,
        "checks": {
            "visual_represents_narration": not has_unresolved_error,
            "correct_subject_visible": plan.get("main_subject"),
            "correct_character_pose": plan.get("character_pose"),
            "appropriate_environment": plan.get("environment"),
            "camera_focus_target": cam_dir.get("focus_subject"),
            "transition": plan.get("transition"),
        },
        "issues_found": issues,
        "corrections_applied": corrections,
    }


def validate_full_scene_plan(
    plan_payload: dict[str, Any],
    save_report_path: Path | None = None,
) -> dict[str, Any]:
    """Validate all scenes in a structured scene plan and write report JSON."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scenes = plan_payload.get("scenes", [])
    results: list[dict[str, Any]] = []
    prev: dict[str, Any] | None = None

    for sc in scenes:
        res = validate_scene_plan_entry(sc, prev_plan=prev)
        results.append(res)
        prev = sc

    passed = sum(1 for r in results if r["status"] in ("PASS", "REVISED_PASS"))
    report = {
        "project": "3D_STORY_STUDIO",
        "total_scenes": len(results),
        "passed_scenes": passed,
        "failed_scenes": len(results) - passed,
        "all_valid": passed == len(results) and len(results) > 0,
        "scene_reports": results,
    }

    target = save_report_path or VALIDATION_REPORT_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
