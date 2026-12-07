"""End-to-end automated production pipeline orchestrator."""

from __future__ import annotations

import argparse
import sys
import time

from src.animate_scenes import animate_scenes
from src.assemble_video import assemble_video
from src.config_loader import load_config
from src.generate_scenes import generate_scenes
from src.generate_script import generate_script, sync_script_data_from_markdown
from src.generate_subtitles import generate_subtitles
from src.generate_voice import generate_voiceover
from src.object_validator import validate_script_objects
from src.quality_check import run_quality_check
from src.render_video import render_all_scenes, render_keyframe_checks
from src.research import research_topic
from src.script_objects import plan_and_build_script_objects
from src.synchronize_audio import synchronize_audio


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Automated 3D Video Factory pipeline.")
    parser.add_argument(
        "--mode",
        choices=["full_pipeline", "script_and_voice_only", "from_script_md", "keyframe_check"],
        default="full_pipeline",
        help="Execution mode for the pipeline.",
    )
    args = parser.parse_args()

    t0 = time.time()
    print("=== Step 1: Validate configuration ===")
    cfg = load_config()
    print(f"Topic: {cfg['video_topic']} | Target: {cfg['video_duration_sec']}s | Voice: {cfg['tts_voice']}")

    if args.mode != "from_script_md":
        print("=== Step 2: Research topic ===")
        research_topic(cfg["video_topic"])

        print("=== Step 3: Generate script & script.md ===")
        generate_script(cfg)
    else:
        print("=== Step 2-3: Loading user-edited script.md ===")
        sync_script_data_from_markdown()

    print("=== Step 4: Generate free Piper TTS voiceover ===")
    generate_voiceover(cfg, use_script_md=(args.mode == "from_script_md"))

    print("=== Step 5: Synchronize scenes to narration timings ===")
    synchronize_audio(cfg)

    print("=== Step 5b: Check script for 3D objects & validate physical environments ===")
    manifest = plan_and_build_script_objects(cfg)
    val_report = validate_script_objects(cfg)
    print(f"Objects planned: {manifest['unique_objects']} | Validated contexts: {val_report['generated_context_environments']}")

    print("=== Step 6: Generate SRT & ASS subtitles ===")
    generate_subtitles(cfg)

    if args.mode == "script_and_voice_only":
        print("=== Running voice quality check ===")
        run_quality_check(cfg, voice_only=True)
        print(f"=== Completed script_and_voice_only in {time.time() - t0:.1f}s ===")
        return

    print("=== Step 7: Generate 3D Blender scenes ===")
    generate_scenes(cfg)

    print("=== Step 8: Animate 3D scenes & cameras ===")
    animate_scenes(cfg)

    if args.mode == "keyframe_check":
        print("=== Step 9: Render fast look-dev keyframe checks ===")
        checks = render_keyframe_checks(cfg)
        print(f"=== KEYFRAME CHECK COMPLETE in {time.time() - t0:.1f}s ({len(checks)} PNGs) ===")
        return

    print("=== Step 9: Render 3D scenes on CPU ===")
    render_all_scenes(cfg)

    print("=== Step 10: Assemble final MP4 with FFmpeg ===")
    assemble_video(cfg)

    print("=== Step 11: Run final quality checks ===")
    report = run_quality_check(cfg, voice_only=False)
    print(
        f"=== SUCCESS in {time.time() - t0:.1f}s | Output: output/final_video.mp4 "
        f"({report['final_video_duration_sec']}s, {report['final_video_bytes']} bytes) ==="
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[PIPELINE ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
