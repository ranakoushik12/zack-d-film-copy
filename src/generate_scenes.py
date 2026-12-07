"""Generates original 3D .blend scenes via Blender Python (and reusable character rig)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT, load_config
from src.generate_script import OUTPUT_SCRIPT_JSON
from src.scene_context_engine import enrich_scene_with_context_plan

BLENDER_SCRIPT = PROJECT_ROOT / "blender" / "scene_builder.py"
CHARACTER_SCRIPT = PROJECT_ROOT / "blender" / "character_rig.py"
HERO_CHAR_BLEND = PROJECT_ROOT / "assets" / "characters" / "hero_character.blend"
SCENES_DIR = PROJECT_ROOT / "output" / "scenes"


def find_blender_executable() -> str:
    """Locate the Blender executable from BLENDER_PATH or PATH."""
    env_path = os.environ.get("BLENDER_PATH", "").strip()
    if env_path and Path(env_path).exists():
        return env_path
    found = shutil.which("blender")
    if found:
        return found
    raise FileNotFoundError(
        "Blender executable not found. Set BLENDER_PATH or run inside Kaggle GPU / GitHub Actions where Blender is installed."
    )


def generate_scenes(cfg: dict[str, Any] | None = None) -> list[Path]:
    """Create one base .blend scene file per script scene."""
    cfg = cfg or load_config()
    if not OUTPUT_SCRIPT_JSON.exists():
        raise FileNotFoundError("Missing output/script_data.json. Run generate_script.py first.")

    if cfg.get("style_mode") == "non_character" or cfg.get("blender_engine") == "THREEJS_WEBGL":
        SCENES_DIR.mkdir(parents=True, exist_ok=True)
        print("[generate_scenes] non_character / THREEJS_WEBGL mode — skipping .blend build.", flush=True)
        return []

    blender_bin = find_blender_executable()
    if not HERO_CHAR_BLEND.exists() or HERO_CHAR_BLEND.stat().st_size < 100_000:
        print("[generate_scenes] Building reusable rigged hero_character.blend...", flush=True)
        char_cmd = [
            blender_bin,
            "-b",
            "--factory-startup",
            "-P",
            str(CHARACTER_SCRIPT),
            "--",
            str(HERO_CHAR_BLEND),
        ]
        c_proc = subprocess.run(char_cmd, capture_output=True, text=True)
        if c_proc.returncode != 0 or not HERO_CHAR_BLEND.exists():
            raise RuntimeError(f"Failed building hero_character.blend:\n{c_proc.stdout}\n{c_proc.stderr}")

    script_data = json.loads(OUTPUT_SCRIPT_JSON.read_text(encoding="utf-8"))
    SCENES_DIR.mkdir(parents=True, exist_ok=True)

    generated: list[Path] = []
    for scene in script_data["scenes"]:
        idx = int(scene["scene_number"])
        enriched = enrich_scene_with_context_plan(scene, idx)
        spec_path = SCENES_DIR / f"scene_{idx:02d}_spec.json"
        blend_path = SCENES_DIR / f"scene_{idx:02d}.blend"
        spec_path.write_text(json.dumps(enriched, indent=2), encoding="utf-8")

        cmd = [
            blender_bin,
            "-b",
            "--factory-startup",
            "-P",
            str(BLENDER_SCRIPT),
            "--",
            "build",
            "--spec",
            str(spec_path),
            "--out",
            str(blend_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not blend_path.exists():
            raise RuntimeError(
                f"Blender failed generating scene {idx}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        generated.append(blend_path)
    return generated


def main() -> None:
    cfg = load_config()
    files = generate_scenes(cfg)
    print(f"[generate_scenes] Generated {len(files)} .blend scenes in {SCENES_DIR}")


if __name__ == "__main__":
    main()
