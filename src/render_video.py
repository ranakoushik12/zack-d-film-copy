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
) -> list[Path]:
    blender_bin = find_blender_executable()
    clips: list[Path] = []
    for scene in timings["scenes"]:
        idx = int(scene["scene_number"])
        anim_blend = SCENES_DIR / f"scene_{idx:02d}_anim.blend"
        if not anim_blend.exists():
            raise FileNotFoundError(f"Missing animated scene {anim_blend}. Run animate_scenes.py first.")

        frames_dir = FRAMES_ROOT / f"scene_{idx:02d}"
        if frames_dir.exists():
            shutil.rmtree(frames_dir)
        frames_dir.mkdir(parents=True, exist_ok=True)

        print(
            f"[render_video] Rendering scene {idx} ({scene['frame_count']} frames, "
            f"{width}x{height}, {engine}/{samples}spp, compositor={use_compositor})...",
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

        tail_lines: list[str] = []
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert proc.stdout is not None
        for line in proc.stdout:
            clean = line.rstrip()
            tail_lines.append(clean)
            if len(tail_lines) > 40:
                tail_lines.pop(0)
            if (
                "Saved:" in clean
                or "Error" in clean
                or ("Time:" in clean and "Remaining:" not in clean and "Updating" not in clean and "Synchronizing" not in clean)
            ):
                print(f"  [scene {idx}] {clean}", flush=True)
        returncode = proc.wait()

        pngs = sorted(frames_dir.glob("frame_*.png"))
        if returncode != 0 or len(pngs) < int(scene["frame_count"]):
            raise RuntimeError(
                f"Blender render failed for scene {idx} (rendered {len(pngs)}/{scene['frame_count']}):\n"
                + "\n".join(tail_lines)
            )

        clip_path = CLIPS_DIR / f"scene_{idx:02d}.mp4"
        _encode_frames_to_clip(frames_dir, clip_path, fps)
        clips.append(clip_path)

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


def render_all_scenes(cfg: dict[str, Any] | None = None) -> list[Path]:
    """Render each animated scene on CPU and encode to an H.264 clip."""
    cfg = cfg or load_config()
    if not OUTPUT_SCENE_TIMINGS.exists():
        raise FileNotFoundError("Missing output/scene_timings.json. Run synchronize_audio.py first.")

    timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
    width = int(cfg["resolution"]["width"])
    height = int(cfg["resolution"]["height"])
    fps = int(cfg["fps"])
    quality = cfg["rendering_quality"]
    engine = cfg["blender_engine"]
    profile_name = cfg.get("quality_profile", "production")
    profile = cfg.get("quality_profiles", {}).get(profile_name, {})
    samples = int(profile.get("cycles_samples", 48 if profile_name == "production" else 16))
    use_compositor = bool(profile.get("use_compositor", profile_name == "production"))

    if engine == "THREEJS_WEBGL":
        return _render_via_threejs_webgl(timings, width, height, fps)
    return _render_via_blender(timings, width, height, fps, quality, engine, samples, use_compositor)


def main() -> None:
    cfg = load_config()
    clips = render_all_scenes(cfg)
    print(f"[render_video] Rendered {len(clips)} scene clips.")


if __name__ == "__main__":
    main()
