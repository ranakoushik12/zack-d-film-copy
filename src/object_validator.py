"""Contextual & spatial 3D object validator and companion environment/attachment generator.

Inspects output/object_manifest.json + output/script_data.json and enforces grounding & realism rules:
- Aircraft / Rocket -> must be either in sky (generates sky_backdrop: sky dome + clouds + wind streaks)
  or on ground (generates runway_ground: tarmac + centerline + horizon sky).
- Mouse / Keyboard / Headphones / Microphone (non-cabin) -> must attach to a computer setup; if no
  computer exists in the scene, automatically generates the computer + desk + connecting cable.
- Pressure chambers & valves -> attaches inlet/outlet manifold_ducts so hardware never floats isolated.
- Standalone props (bottle, clock, battery, lock, server_rack, compound objects) -> grounded onto
  a physical support_pedestal or desk_surface.
- Planets -> adds starfield_cosmos backdrop.

Writes output/validation_report.json and updates script_data.json, scene_timings.json, and object_manifest.json.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT, load_config
from src.generate_script import OUTPUT_SCRIPT_JSON
from src.script_objects import (
    OUTPUT_OBJECT_MANIFEST,
    OUTPUT_SCENE_TIMINGS,
    plan_and_build_script_objects,
)

OUTPUT_VALIDATION_REPORT = PROJECT_ROOT / "output" / "validation_report.json"

_GROUND_KEYWORDS = ("land", "landing", "runway", "tarmac", "airport", "ground", "parked", "taxi")
_SKY_KEYWORDS = ("climb", "climbing", "altitude", "cruising", "fly", "flying", "sky", "cloud", "clouds", "air")


def _detect_flight_mode(text: str) -> str:
    low = text.lower()
    if any(re.search(rf"\b{kw}\b", low) for kw in _GROUND_KEYWORDS):
        return "ground"
    return "sky"


def validate_and_augment_scene(scene: dict[str, Any], style_mode: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate objects in one scene, add required ground/sky/computer companions, and log rules."""
    blueprints = list(scene.get("object_blueprints", []))
    env_name = scene.get("environment", "modern_room")
    text = " ".join(
        [
            str(scene.get("narration", "")),
            str(scene.get("visual_description", "")),
            str(scene.get("prop_label", "")),
        ]
    )

    obj_ids = [b.get("object_id") for b in blueprints]
    context_props: list[str] = list(scene.get("context_props", []))
    rules_checked: list[dict[str, Any]] = []

    def add_context_prop(name: str) -> None:
        if name not in context_props:
            context_props.append(name)

    def ensure_object(obj_id: str, reason: str, anim: str = "grounded_static") -> None:
        if obj_id not in obj_ids:
            obj_ids.append(obj_id)
            blueprints.append(
                {
                    "object_id": obj_id,
                    "source": "validator_generated",
                    "reason": reason,
                    "animation": anim,
                    "placement": "grounded",
                    "blender_skip": False,
                }
            )

    # Rule 1: Aircraft / Rocket must be in sky OR on ground runway (never empty black void)
    for bp in blueprints:
        oid = bp.get("object_id")
        if oid in ("aircraft", "rocket"):
            mode = _detect_flight_mode(text)
            if mode == "ground":
                bp["placement"] = "ground"
                bp["altitude_y"] = 0.0
                add_context_prop("runway_ground")
                rules_checked.append(
                    {
                        "rule": "air_or_ground",
                        "object": oid,
                        "resolved_state": "ground",
                        "generated": ["runway_ground"],
                    }
                )
            else:
                bp["placement"] = "sky"
                bp["altitude_y"] = 0.55
                add_context_prop("sky_backdrop")
                rules_checked.append(
                    {
                        "rule": "air_or_ground",
                        "object": oid,
                        "resolved_state": "sky",
                        "generated": ["sky_backdrop"],
                    }
                )

    # Rule 1b: Submarine / Ship / Marine vessels MUST have ocean water (bubbles + seafloor / water surface)
    for bp in blueprints:
        oid = bp.get("object_id")
        if oid in ("submarine", "ship"):
            water_ctx = "ocean_water" if oid == "submarine" or "underwater" in text.lower() or "deep" in text.lower() else "ocean_surface"
            bp["placement"] = "water"
            add_context_prop(water_ctx)
            rules_checked.append(
                {
                    "rule": "marine_water_required",
                    "object": oid,
                    "resolved_state": water_ctx,
                    "generated": [water_ctx],
                }
            )
        elif oid == "car":
            bp["placement"] = "road"
            add_context_prop("road_ground")
            rules_checked.append(
                {
                    "rule": "vehicle_road_required",
                    "object": oid,
                    "resolved_state": "road",
                    "generated": ["road_ground"],
                }
            )

    # Rule 2: Mouse / Keyboard / Headphones / Microphone attach to a Computer (auto-generate computer + desk + cable)
    attachable = [
        bp for bp in blueprints
        if bp.get("object_id") in ("mouse", "keyboard", "headphones", "microphone")
        and not (bp.get("object_id") == "headphones" and env_name == "airplane_cabin")
    ]
    if attachable:
        had_computer = "computer" in obj_ids
        ensure_object("computer", reason="Attached host workstation for desk peripherals", anim="grounded_static")
        add_context_prop("desk_surface")
        for bp in attachable:
            bp["attach_to"] = "computer"
            bp["attachment_cable"] = True
            bp["placement"] = "desk_surface"
        rules_checked.append(
            {
                "rule": "peripheral_attaches_to_computer",
                "objects": [b.get("object_id") for b in attachable],
                "computer_already_present": had_computer,
                "generated": ([] if had_computer else ["computer"]) + ["desk_surface", "attachment_cable"],
            }
        )

    # Rule 3: Pressure chambers & valves require connecting manifold ducts (no floating isolated pipe hardware)
    piping_objs = [bp for bp in blueprints if bp.get("object_id") in ("pressure_chamber", "equalization_valve") and not bp.get("blender_skip")]
    if piping_objs:
        add_context_prop("manifold_ducts")
        for bp in piping_objs:
            bp["placement"] = "duct_mounted"
        rules_checked.append(
            {
                "rule": "piping_manifold_context",
                "objects": [b.get("object_id") for b in piping_objs],
                "generated": ["manifold_ducts"],
            }
        )

    # Rule 4: Planetary bodies require cosmos starfield backdrop
    if any(bp.get("object_id") == "planet" for bp in blueprints):
        add_context_prop("starfield_cosmos")
        rules_checked.append({"rule": "cosmos_backdrop", "objects": ["planet"], "generated": ["starfield_cosmos"]})

    # Rule 5: Any remaining ungrounded object without sky/water/ground/desk/duct receives a support pedestal
    has_ground_or_medium = any(
        cp in context_props for cp in ("sky_backdrop", "runway_ground", "ocean_water", "ocean_surface", "road_ground", "desk_surface", "manifold_ducts")
    )
    for bp in blueprints:
        if not bp.get("placement"):
            bp["placement"] = "grounded"
            if not has_ground_or_medium:
                add_context_prop("support_pedestal")
                rules_checked.append(
                    {
                        "rule": "surface_grounding",
                        "object": bp.get("object_id"),
                        "generated": ["support_pedestal"],
                    }
                )

    scene["scene_objects"] = obj_ids
    scene["object_blueprints"] = blueprints
    scene["context_props"] = context_props
    scene["validation_rules"] = rules_checked
    return scene, rules_checked


def validate_script_objects(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run contextual object validation on the active script & timings and write validation_report.json."""
    cfg = cfg or load_config()
    if not OUTPUT_SCRIPT_JSON.exists():
        raise FileNotFoundError("Missing output/script_data.json. Run generate_script.py first.")
    if not OUTPUT_OBJECT_MANIFEST.exists():
        plan_and_build_script_objects(cfg)

    style_mode = cfg.get("style_mode", "zack_d_films")
    script_data = json.loads(OUTPUT_SCRIPT_JSON.read_text(encoding="utf-8"))

    scene_reports: list[dict[str, Any]] = []
    all_objects: list[str] = []
    all_context_props: list[str] = []

    for scene in script_data.get("scenes", []):
        updated_scene, rules = validate_and_augment_scene(scene, style_mode=style_mode)
        for oid in updated_scene.get("scene_objects", []):
            if oid not in all_objects:
                all_objects.append(oid)
        for cp in updated_scene.get("context_props", []):
            if cp not in all_context_props:
                all_context_props.append(cp)
        scene_reports.append(
            {
                "scene_number": int(updated_scene.get("scene_number", 1)),
                "scene_objects": updated_scene["scene_objects"],
                "context_props": updated_scene["context_props"],
                "rules_checked": rules,
            }
        )

    OUTPUT_SCRIPT_JSON.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

    # Mirror validated blueprints + context_props into object_manifest.json and scene_timings.json
    manifest = {
        "topic": script_data.get("topic", cfg.get("video_topic", "")),
        "style_mode": style_mode,
        "unique_objects": all_objects,
        "unique_context_props": all_context_props,
        "scenes": [
            {
                "scene_number": int(s.get("scene_number", 1)),
                "scene_objects": s.get("scene_objects", []),
                "context_props": s.get("context_props", []),
                "object_blueprints": s.get("object_blueprints", []),
            }
            for s in script_data.get("scenes", [])
        ],
    }
    OUTPUT_OBJECT_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    if OUTPUT_SCENE_TIMINGS.exists():
        timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
        by_num = {int(s["scene_number"]): s for s in script_data.get("scenes", [])}
        for ts in timings.get("scenes", []):
            src = by_num.get(int(ts.get("scene_number", 0)))
            if src:
                ts["scene_objects"] = src.get("scene_objects", [])
                ts["object_blueprints"] = src.get("object_blueprints", [])
                ts["context_props"] = src.get("context_props", [])
        OUTPUT_SCENE_TIMINGS.write_text(json.dumps(timings, indent=2), encoding="utf-8")

    report = {
        "status": "passed",
        "topic": script_data.get("topic", ""),
        "style_mode": style_mode,
        "validated_objects": all_objects,
        "generated_context_environments": all_context_props,
        "scenes": scene_reports,
    }
    OUTPUT_VALIDATION_REPORT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_VALIDATION_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    cfg = load_config()
    report = validate_script_objects(cfg)
    print(
        f"[object_validator] Validated {len(report['scenes'])} scenes | "
        f"Objects: {report['validated_objects']} | Contexts: {report['generated_context_environments']}"
    )


if __name__ == "__main__":
    main()
