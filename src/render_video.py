"""Renders animated 3D scenes (via Three.js WebGL or Blender) to PNG frames and H.264 clips."""

from __future__ import annotations

import functools
import http.server
import json
import shutil
import socketserver
import subprocess
import threading
from pathlib import Path
from typing import Any

from src.checkpoints import (
    LOGS_DIR,
    CheckpointManager,
    count_valid_frames,
    prune_corrupt_frames,
    record_render_provenance,
)
from src.config_loader import PROJECT_ROOT, load_config
from src.generate_scenes import BLENDER_SCRIPT, SCENES_DIR, find_blender_executable
from src.synchronize_audio import OUTPUT_SCENE_TIMINGS

FRAMES_ROOT = PROJECT_ROOT / "output" / "frames"
CLIPS_DIR = PROJECT_ROOT / "output" / "clips"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def _encode_frames_to_clip(frames_dir: Path, clip_path: Path, fps: int) -> None:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise FileNotFoundError("ffmpeg executable not found in PATH.")

    clip_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-y",
        "-framerate",
        str(fps),
        "-i",
        str(frames_dir / "frame_%05d.png"),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "18",
        "-preset",
        "veryfast",
        str(clip_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not clip_path.exists():
        raise RuntimeError(f"FFmpeg clip encoding failed:\n{proc.stderr}")


def _render_via_threejs_webgl(
    timings: dict[str, Any],
    width: int,
    height: int,
    fps: int,
) -> list[Path]:
    """Render deterministic PBR Three.js WebGL frames via headless Chromium + SwiftShader."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "playwright is required for THREEJS_WEBGL rendering. Install via: pip install playwright && playwright install chromium"
        ) from exc

    handler = functools.partial(_QuietHandler, directory=str(PROJECT_ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()

    clips: list[Path] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ],
            )
            page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
            errors: list[str] = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{port}/web_renderer/index.html", wait_until="networkidle")
            page.wait_for_function("() => typeof window.loadTimings === 'function'")
            page.evaluate(f"window.initViewport({width}, {height})")
            page.evaluate("(data) => window.loadTimings(data)", timings)

            for scene in timings["scenes"]:
                idx = int(scene["scene_number"])
                frame_count = int(scene["frame_count"])
                global_start = int(scene["global_frame_start"])

                frames_dir = FRAMES_ROOT / f"scene_{idx:02d}"
                if frames_dir.exists():
                    shutil.rmtree(frames_dir)
                frames_dir.mkdir(parents=True, exist_ok=True)

                print(
                    f"[render_video] Rendering scene {idx} ({frame_count} frames, {width}x{height}, THREEJS_WEBGL)...",
                    flush=True,
                )
                for local_idx in range(frame_count):
                    t_sec = (global_start + local_idx) / float(fps)
                    page.evaluate(f"window.setTime({t_sec:.6f})")
                    frame_path = frames_dir / f"frame_{local_idx + 1:05d}.png"
                    page.screenshot(path=str(frame_path), type="png")
                    if (local_idx + 1) % 24 == 0 or local_idx + 1 == frame_count:
                        print(f"  [scene {idx}] Frame {local_idx + 1}/{frame_count}", flush=True)

                if errors:
                    raise RuntimeError(f"WebGL page errors: {'; '.join(errors)}")

                clip_path = CLIPS_DIR / f"scene_{idx:02d}.mp4"
                _encode_frames_to_clip(frames_dir, clip_path, fps)
                clips.append(clip_path)

            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()

    return clips


def _render_via_blender(
    timings: dict[str, Any],
    width: int,
    height: int,
    fps: int,
    quality: str,
    engine: str,
    samples: int = 32,
    use_compositor: bool = False,
    resume: bool = False,
    ckpt: CheckpointManager | None = None,
) -> list[Path]:
    blender_bin = find_blender_executable()
    ver_proc = subprocess.run([blender_bin, "--version"], capture_output=True, text=True)
    blender_ver = ver_proc.stdout.splitlines()[0].strip() if ver_proc.returncode == 0 and ver_proc.stdout else ""

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    clips: list[Path] = []
    provenance_scenes: list[dict[str, Any]] = []

    for scene in timings["scenes"]:
        idx = int(scene["scene_number"])
        expected_frames = int(scene["frame_count"])
        clip_path = CLIPS_DIR / f"scene_{idx:02d}.mp4"
        frames_dir = FRAMES_ROOT / f"scene_{idx:02d}"
        log_path = LOGS_DIR / f"render_scene_{idx:02d}.log"

        if resume and clip_path.exists() and clip_path.stat().st_size > 10_000:
            existing_valid = count_valid_frames(frames_dir)
            if len(existing_valid) >= expected_frames:
                print(
                    f"[render_video] Resuming: reusing completed clip for scene {idx} ({len(existing_valid)} frames).",
                    flush=True,
                )
                clips.append(clip_path)
                provenance_scenes.append(
                    {"scene_number": idx, "frames_rendered": len(existing_valid), "clip": str(clip_path), "log": str(log_path)}
                )
                continue

        anim_blend = SCENES_DIR / f"scene_{idx:02d}_anim.blend"
        if not anim_blend.exists():
            raise FileNotFoundError(f"Missing animated scene {anim_blend}. Run animate_scenes.py first.")

        if resume:
            frames_dir.mkdir(parents=True, exist_ok=True)
            removed = prune_corrupt_frames(frames_dir)
            valid_before = count_valid_frames(frames_dir)
            if removed or valid_before:
                print(
                    f"[render_video] Resuming scene {idx}: {len(valid_before)}/{expected_frames} valid frames cached "
                    f"(pruned {removed} corrupt).",
                    flush=True,
                )
        else:
            if frames_dir.exists():
                shutil.rmtree(frames_dir)
            frames_dir.mkdir(parents=True, exist_ok=True)

        print(
            f"[render_video] Rendering scene {idx} ({expected_frames} frames, "
            f"{width}x{height}, {engine}/{samples}spp, compositor={use_compositor}, resume={resume})...",
            flush=True,
        )
        cmd = [
            blender_bin,
            "-b",
            str(anim_blend),
            "-P",
            str(BLENDER_SCRIPT),
            "--",
            "render",
            "--frames-dir",
            str(frames_dir),
            "--quality",
            quality,
            "--engine",
            engine,
            "--width",
            str(width),
            "--height",
            str(height),
            "--fps",
            str(fps),
            "--samples",
            str(samples),
        ]
        if use_compositor:
            cmd.append("--compositor")
        if resume:
            cmd.append("--resume")

        tail_lines: list[str] = []
        with log_path.open("w", encoding="utf-8") as log_fh:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            assert proc.stdout is not None
            for line in proc.stdout:
                log_fh.write(line)
                clean = line.rstrip()
                tail_lines.append(clean)
                if len(tail_lines) > 40:
                    tail_lines.pop(0)
                if (
                    "Saved:" in clean
                    or "Error" in clean
                    or "Cycles GPU enabled" in clean
                    or ("Time:" in clean and "Remaining:" not in clean and "Updating" not in clean and "Synchronizing" not in clean)
                ):
                    print(f"  [scene {idx}] {clean}", flush=True)
            returncode = proc.wait()

        prune_corrupt_frames(frames_dir)
        pngs = count_valid_frames(frames_dir)
        if returncode != 0 or len(pngs) < expected_frames:
            raise RuntimeError(
                f"Blender render failed for scene {idx} (rendered {len(pngs)}/{expected_frames}, log={log_path}):\n"
                + "\n".join(tail_lines)
            )

        _encode_frames_to_clip(frames_dir, clip_path, fps)
        clips.append(clip_path)
        provenance_scenes.append(
            {"scene_number": idx, "frames_rendered": len(pngs), "clip": str(clip_path), "log": str(log_path)}
        )
        if ckpt:
            ckpt.mark_scene_rendered(idx, clip_path, len(pngs), log_path)

    record_render_provenance("blender", engine, blender_bin, blender_ver, provenance_scenes)
    return clips


def render_keyframe_checks(cfg: dict[str, Any] | None = None) -> list[Path]:
    """Render 2 look-dev keyframes per Blender scene into output/keyframe_checks/ for fast visual QA."""
    cfg = cfg or load_config()
    if not OUTPUT_SCENE_TIMINGS.exists():
        raise FileNotFoundError("Missing output/scene_timings.json. Run synchronize_audio.py first.")
    timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
    width = int(cfg["resolution"]["width"])
    height = int(cfg["resolution"]["height"])
    fps = int(cfg["fps"])
    quality = cfg["rendering_quality"]
    engine = cfg["blender_engine"]
    profile_name = cfg.get("quality_profile", "preview")
    profile = cfg.get("quality_profiles", {}).get(profile_name, {})
    samples = int(profile.get("cycles_samples", 6))
    blender_bin = find_blender_executable()

    checks_dir = PROJECT_ROOT / "output" / "keyframe_checks"
    if checks_dir.exists():
        shutil.rmtree(checks_dir)
    checks_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[Path] = []
    for scene in timings["scenes"]:
        idx = int(scene["scene_number"])
        fc = max(10, int(scene["frame_count"]))
        anim_blend = SCENES_DIR / f"scene_{idx:02d}_anim.blend"
        scene_out = checks_dir / f"scene_{idx:02d}"
        scene_out.mkdir(parents=True, exist_ok=True)
        for frame_num in (max(2, fc // 4), max(4, (3 * fc) // 4)):
            cmd = [
                blender_bin, "-b", str(anim_blend), "-P", str(BLENDER_SCRIPT), "--",
                "render", "--frames-dir", str(scene_out), "--quality", quality,
                "--engine", engine, "--width", str(width), "--height", str(height),
                "--fps", str(fps), "--samples", str(samples), "--single-frame", str(frame_num),
            ]
            subprocess.run(cmd, check=True)
            img = scene_out / f"check_{frame_num:05d}.png"
            if img.exists():
                rendered.append(img)
    return rendered


def render_all_scenes(
    cfg: dict[str, Any] | None = None,
    resume: bool = False,
    ckpt: CheckpointManager | None = None,
) -> list[Path]:
    """Render each animated scene via primary Blender engine (or preview WebGL for non_character)."""
    cfg = cfg or load_config()
    if not OUTPUT_SCENE_TIMINGS.exists():
        raise FileNotFoundError("Missing output/scene_timings.json. Run synchronize_audio.py first.")

    timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
    width = int(cfg["resolution"]["width"])
    height = int(cfg["resolution"]["height"])
    fps = int(cfg["fps"])
    quality = cfg["rendering_quality"]
    engine = cfg["blender_engine"]
    style_mode = cfg.get("style_mode", "zack_d_films")
    profile_name = cfg.get("quality_profile", "production")
    profile = cfg.get("quality_profiles", {}).get(profile_name, {})
    samples = int(profile.get("cycles_samples", 48 if profile_name == "production" else 16))
    use_compositor = bool(profile.get("use_compositor", profile_name == "production"))

    if engine == "THREEJS_WEBGL":
        if style_mode == "zack_d_films" and cfg.get("require_blender_for_production", True):
            raise RuntimeError("Refusing non-Blender output: Blender is required as primary renderer for zack_d_films.")
        clips = _render_via_threejs_webgl(timings, width, height, fps)
        record_render_provenance(
            "webgl_preview",
            "THREEJS_WEBGL",
            None,
            None,
            [{"scene_number": i + 1, "clip": str(c)} for i, c in enumerate(clips)],
        )
        return clips
    return _render_via_blender(
        timings,
        width,
        height,
        fps,
        quality,
        engine,
        samples,
        use_compositor,
        resume=resume,
        ckpt=ckpt,
    )


def main() -> None:
    cfg = load_config()
    clips = render_all_scenes(cfg)
    print(f"[render_video] Rendered {len(clips)} scene clips.")


if __name__ == "__main__":
    main()
