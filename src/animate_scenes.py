"""Applies synchronized keyframe animations and camera motions to .blend scenes."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from src.config_loader import load_config
from src.generate_scenes import BLENDER_SCRIPT, SCENES_DIR, find_blender_executable
from src.scene_context_engine import enrich_scene_with_context_plan
from src.synchronize_audio import OUTPUT_SCENE_TIMINGS


def animate_scenes(cfg: dict[str, Any] | None = None) -> list[Path]:
    """Animate every scene .blend file to match its exact synchronized frame count."""
    cfg = cfg or load_config()
    if not OUTPUT_SCENE_TIMINGS.exists():
        raise FileNotFoundError("Missing output/scene_timings.json. Run synchronize_audio.py first.")

    if cfg.get("style_mode") == "non_character" or cfg.get("blender_engine") == "THREEJS_WEBGL":
        print("[animate_scenes] non_character / THREEJS_WEBGL mode — animations driven by WebGL timeline.", flush=True)
        return []

    blender_bin = find_blender_executable()
    timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
    animated: list[Path] = []

    for scene in timings["scenes"]:
        idx = int(scene["scene_number"])
        enriched = enrich_scene_with_context_plan(scene, idx)
        in_blend = SCENES_DIR / f"scene_{idx:02d}.blend"
        out_blend = SCENES_DIR / f"scene_{idx:02d}_anim.blend"
        spec_path = SCENES_DIR / f"scene_{idx:02d}_timed.json"
        if not in_blend.exists():
            raise FileNotFoundError(f"Missing base scene {in_blend}. Run generate_scenes.py first.")

        spec_path.write_text(json.dumps(enriched, indent=2), encoding="utf-8")
        cmd = [
            blender_bin,
            "-b",
            str(in_blend),
            "-P",
            str(BLENDER_SCRIPT),
            "--",
            "animate",
            "--spec",
            str(spec_path),
            "--out",
            str(out_blend),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not out_blend.exists():
            raise RuntimeError(
                f"Blender failed animating scene {idx}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        animated.append(out_blend)
    return animated


def main() -> None:
    cfg = load_config()
    files = animate_scenes(cfg)
    print(f"[animate_scenes] Animated {len(files)} .blend scenes.")


if __name__ == "__main__":
    main()
