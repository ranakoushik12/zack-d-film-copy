"""Verification Suite & Blender Preview Driver for the Context-Aware Scene Engine.

Tests all 5 required semantic scenarios plus anatomical/microscopic separation
and progressive shot bridging, outputs structured JSON scene plans, and when
invoked with `--render-blender`, executes real Blender 4.2.3 LTS builds and
renders Cycles preview PNGs into `output/context_previews/`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.scene_context_engine import generate_full_scene_plan
from src.scene_validation import validate_full_scene_plan


REQUIRED_CASES: list[dict[str, Any]] = [
    {
        "id": "case_1",
        "title": "Sleeping in Bedroom",
        "prompt": "A person falls asleep in a bedroom.",
        "expected_env": "bedroom",
        "expected_poses": ("sleeping_back", "sleeping_side"),
        "expected_eyes_closed": True,
        "preview_frames": [("case_1.png", 10), ("case_1_closeup.png", 44)],
    },
    {
        "id": "case_2",
        "title": "Human Brain Discussion",
        "prompt": "A person is discussing the human brain.",
        "expected_env": "anatomical_brain",
        "expected_subject": "human_brain",
        "expected_scale": "anatomical",
        "expected_poses": ("pointing", "talking"),
        "preview_frames": [("case_2.png", 6), ("case_2_closeup.png", 42)],
    },
    {
        "id": "case_3",
        "title": "Airplane Flying in Sky",
        "prompt": "An airplane is flying through the sky.",
        "expected_env": "outdoor_sky",
        "expected_subject": "airplane",
        "expected_movement": "tracking",
        "preview_frames": [("case_3.png", 24)],
    },
    {
        "id": "case_4",
        "title": "Car Parked in Garage",
        "prompt": "A car is parked inside a garage.",
        "expected_env": "garage",
        "expected_subject": "car",
        "preview_frames": [("case_4.png", 18)],
    },
    {
        "id": "case_5",
        "title": "Car Driving on Highway",
        "prompt": "A car is driving on a highway.",
        "expected_env": "highway",
        "expected_subject": "car",
        "expected_movement": "tracking",
        "preview_frames": [("case_5.png", 28)],
    },
]

BONUS_DISCRIMINATION_PROMPTS = [
    "A person thinks about how brain activity spreads across the cortex.",
    "Microscopic neurons fire electrical signals down long axons.",
    "Brain cells nourish and protect nearby neural networks.",
    "A submarine dives deep under the ocean.",
]


def _find_blender() -> str | None:
    for env_var in ("BLENDER_PATH", "BLENDER_BIN"):
        env_bin = os.environ.get(env_var)
        if env_bin and Path(env_bin).exists():
            return env_bin
    for cand in ("blender", "/usr/local/bin/blender", "/usr/bin/blender"):
        found = shutil.which(cand) if not cand.startswith("/") else (cand if Path(cand).exists() else None)
        if found:
            return found
    return None


def run_semantic_and_validation_tests() -> dict[str, Any]:
    """Run deterministic assertions on all 5 required cases + discrimination suite."""
    output_dir = PROJECT_ROOT / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    case_results: list[dict[str, Any]] = []
    for case in REQUIRED_CASES:
        plan_payload = generate_full_scene_plan(
            [case["prompt"]],
            topic=case["title"],
            style_mode="zack_d_films",
        )
        val_report = validate_full_scene_plan(plan_payload)
        scene = plan_payload["scenes"][0]

        assert scene["environment"] == case["expected_env"], (
            f"{case['id']}: expected env {case['expected_env']}, got {scene['environment']}"
        )
        if "expected_poses" in case:
            assert scene["character_pose"] in case["expected_poses"], (
                f"{case['id']}: expected pose in {case['expected_poses']}, got {scene['character_pose']}"
            )
        if "expected_eyes_closed" in case:
            assert scene["pose_details"]["eyes_closed"] is case["expected_eyes_closed"], (
                f"{case['id']}: expected eyes_closed={case['expected_eyes_closed']}"
            )
        if "expected_subject" in case:
            assert scene["main_subject"] == case["expected_subject"], (
                f"{case['id']}: expected subject {case['expected_subject']}, got {scene['main_subject']}"
            )
        if "expected_scale" in case:
            assert scene["visual_scale"] == case["expected_scale"], (
                f"{case['id']}: expected scale {case['expected_scale']}, got {scene['visual_scale']}"
            )
        if "expected_movement" in case:
            assert scene["camera_movement"] == case["expected_movement"], (
                f"{case['id']}: expected camera_movement {case['expected_movement']}, got {scene['camera_movement']}"
            )
        assert val_report["all_valid"], f"{case['id']} failed pre-render validation: {val_report}"

        case_results.append({
            "case_id": case["id"],
            "title": case["title"],
            "preview_frames": case["preview_frames"],
            "scene_plan": scene,
            "validation": val_report["scene_reports"][0],
        })

    # Progressive transition & subject separation test across multi-sentence story
    story_plan = generate_full_scene_plan(
        BONUS_DISCRIMINATION_PROMPTS,
        topic="Brain to Neurons & Submarine",
        style_mode="zack_d_films",
    )
    story_val = validate_full_scene_plan(story_plan)
    s0, s1, s2, s3 = story_plan["scenes"]
    assert s0["main_subject"] == "brain_activity", f"Expected brain_activity, got {s0['main_subject']}"
    assert s0["visual_scale"] == "anatomical"
    assert s1["main_subject"] == "neurons", f"Expected neurons, got {s1['main_subject']}"
    assert s1["visual_scale"] == "microscopic"
    assert s2["main_subject"] == "brain_cells", f"Expected brain_cells, got {s2['main_subject']}"
    assert s3["environment"] == "ocean_underwater", f"Expected ocean_underwater, got {s3['environment']}"
    assert s3["main_subject"] == "submarine", f"Expected submarine, got {s3['main_subject']}"
    assert story_val["all_valid"], f"Discrimination story validation failed: {story_val}"

    combined = {
        "required_cases_passed": len(case_results),
        "cases": case_results,
        "discrimination_and_continuity": story_plan,
        "discrimination_validation": story_val,
    }
    plans_out = output_dir / "context_test_plans.json"
    plans_out.write_text(json.dumps(combined, indent=2), encoding="utf-8")
    print(f"[verify_context_engine] All {len(case_results)} required cases + discrimination checks PASSED -> {plans_out}")
    return combined


def render_blender_previews(combined: dict[str, Any]) -> list[str]:
    """Execute real Blender 4.2+ build, animation, and preview renders for all 5 cases."""
    blender_bin = _find_blender()
    if not blender_bin:
        raise RuntimeError("Blender executable not found on PATH / BLENDER_BIN.")

    previews_dir = PROJECT_ROOT / "output" / "context_previews"
    scenes_dir = PROJECT_ROOT / "output" / "context_scenes"
    previews_dir.mkdir(parents=True, exist_ok=True)
    scenes_dir.mkdir(parents=True, exist_ok=True)

    # Ensure reusable rigged hero character asset exists
    hero_blend = PROJECT_ROOT / "assets" / "characters" / "hero_character.blend"
    if not hero_blend.exists() or hero_blend.stat().st_size < 100_000:
        print("[verify_context_engine] Building hero_character.blend in Blender...")
        subprocess.run(
            [blender_bin, "-b", "--factory-startup", "-P", str(PROJECT_ROOT / "blender" / "character_rig.py"), "--", str(hero_blend)],
            check=True,
        )

    rendered_paths: list[str] = []
    for item in combined["cases"]:
        cid = item["case_id"]
        spec = dict(item["scene_plan"])
        spec["frame_count"] = 48
        spec["fps"] = 24

        spec_path = scenes_dir / f"{cid}_spec.json"
        blend_path = scenes_dir / f"{cid}.blend"
        anim_path = scenes_dir / f"{cid}_anim.blend"
        spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")

        print(f"[verify_context_engine] Building Blender scene for {cid}: {spec['narration_sentence']}")
        subprocess.run(
            [
                blender_bin, "-b", "--factory-startup",
                "-P", str(PROJECT_ROOT / "blender" / "scene_builder.py"),
                "--", "build", "--spec", str(spec_path), "--out", str(blend_path),
            ],
            check=True,
        )

        subprocess.run(
            [
                blender_bin, "-b", str(blend_path),
                "-P", str(PROJECT_ROOT / "blender" / "scene_builder.py"),
                "--", "animate", "--spec", str(spec_path), "--out", str(anim_path),
            ],
            check=True,
        )

        for filename, frame_idx in item["preview_frames"]:
            out_dir = previews_dir / f"{cid}_{frame_idx}"
            out_dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [
                    blender_bin, "-b", str(anim_path),
                    "-P", str(PROJECT_ROOT / "blender" / "scene_builder.py"),
                    "--", "render",
                    "--frames-dir", str(out_dir),
                    "--width", "540",
                    "--height", "960",
                    "--fps", "24",
                    "--samples", "8",
                    "--single-frame", str(frame_idx),
                ],
                check=True,
            )
            pngs = sorted(out_dir.glob("*.png"))
            if not pngs:
                raise FileNotFoundError(f"Blender failed to produce PNG in {out_dir}")
            src_png = pngs[-1]
            dst_png = previews_dir / filename
            shutil.copy2(src_png, dst_png)
            rendered_paths.append(str(dst_png))
            print(f"[verify_context_engine] Rendered real Blender preview: {dst_png} ({dst_png.stat().st_size} bytes)")

    return rendered_paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Context-Aware Scene Engine & render Blender previews.")
    parser.add_argument("--render-blender", action="store_true", help="Render real Blender preview PNGs for all 5 cases.")
    args = parser.parse_args()

    combined = run_semantic_and_validation_tests()
    if args.render_blender:
        render_blender_previews(combined)


if __name__ == "__main__":
    main()
