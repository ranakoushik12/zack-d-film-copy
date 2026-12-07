"""Automated quality checks for rendered MP4 video and Piper WAV narration."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from src.assemble_video import OUTPUT_FINAL_MP4
from src.checkpoints import PROVENANCE_FILE
from src.config_loader import PROJECT_ROOT, load_config
from src.generate_voice import OUTPUT_METADATA, OUTPUT_WAV

OUTPUT_QUALITY_REPORT = PROJECT_ROOT / "output" / "quality_report.json"


def _run_ffprobe(media_path: Path) -> dict[str, Any]:
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        raise FileNotFoundError("ffprobe executable not found in PATH.")
    cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(media_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {media_path}: {proc.stderr}")
    return json.loads(proc.stdout)


def _measure_audio_levels(media_path: Path) -> dict[str, float]:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise FileNotFoundError("ffmpeg executable not found in PATH.")
    cmd = [ffmpeg_bin, "-i", str(media_path), "-af", "volumedetect", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    max_match = re.search(r"max_volume:\s*([-\d.]+)\s*dB", proc.stderr)
    return {
        "mean_volume_db": float(mean_match.group(1)) if mean_match else -99.0,
        "max_volume_db": float(max_match.group(1)) if max_match else -99.0,
    }


def run_quality_check(cfg: dict[str, Any] | None = None, voice_only: bool = False) -> dict[str, Any]:
    """Verify generated audio and final MP4 meet quality, sync, and playback standards."""
    cfg = cfg or load_config()
    checks: list[dict[str, Any]] = []

    if not OUTPUT_WAV.exists() or OUTPUT_WAV.stat().st_size < 1000:
        raise RuntimeError("narration.wav is missing or empty.")

    wav_levels = _measure_audio_levels(OUTPUT_WAV)
    wav_audible = wav_levels["mean_volume_db"] > -45.0 and wav_levels["max_volume_db"] > -25.0
    checks.append({"name": "narration_wav_audible", "passed": wav_audible, **wav_levels})
    if not wav_audible:
        raise RuntimeError(f"narration.wav appears silent or too quiet: {wav_levels}")

    meta = json.loads(OUTPUT_METADATA.read_text(encoding="utf-8")) if OUTPUT_METADATA.exists() else {}
    report: dict[str, Any] = {
        "status": "passed",
        "voice_only": voice_only,
        "narration_duration_sec": meta.get("total_duration_sec"),
        "checks": checks,
    }

    if not voice_only:
        if not OUTPUT_FINAL_MP4.exists() or OUTPUT_FINAL_MP4.stat().st_size < 10000:
            raise RuntimeError("final_video.mp4 is missing or unexpectedly small.")

        probe = _run_ffprobe(OUTPUT_FINAL_MP4)
        streams = probe.get("streams", [])
        v_streams = [s for s in streams if s.get("codec_type") == "video"]
        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        if not v_streams or not a_streams:
            raise RuntimeError(f"Missing video or audio stream in final_video.mp4: {streams}")

        vs = v_streams[0]
        exp_w = int(cfg["resolution"]["width"])
        exp_h = int(cfg["resolution"]["height"])
        actual_w = int(vs.get("width", 0))
        actual_h = int(vs.get("height", 0))
        res_ok = (actual_w == exp_w and actual_h == exp_h)
        checks.append(
            {
                "name": "video_resolution_and_codec",
                "passed": res_ok and vs.get("codec_name") == "h264",
                "width": actual_w,
                "height": actual_h,
                "codec": vs.get("codec_name"),
                "pix_fmt": vs.get("pix_fmt"),
            }
        )

        video_dur = float(probe.get("format", {}).get("duration", 0.0))
        audio_dur = float(meta.get("total_duration_sec", video_dur))
        drift = abs(video_dur - audio_dur)
        sync_ok = drift <= 1.0 and video_dur > 2.0
        checks.append(
            {
                "name": "audio_video_sync",
                "passed": sync_ok,
                "video_duration_sec": round(video_dur, 3),
                "audio_duration_sec": round(audio_dur, 3),
                "drift_sec": round(drift, 3),
            }
        )

        mp4_levels = _measure_audio_levels(OUTPUT_FINAL_MP4)
        mp4_audio_ok = mp4_levels["mean_volume_db"] > -45.0
        checks.append({"name": "final_mp4_audio", "passed": mp4_audio_ok, **mp4_levels})

        if cfg.get("style_mode", "zack_d_films") == "zack_d_films":
            prov_ok = False
            prov_backend = "missing"
            if PROVENANCE_FILE.exists():
                prov = json.loads(PROVENANCE_FILE.read_text(encoding="utf-8"))
                prov_backend = prov.get("backend", "")
                scene_logs = [Path(s.get("log", "")) for s in prov.get("scenes", [])]
                prov_ok = (prov_backend == "blender") and len(scene_logs) > 0 and all(p.exists() for p in scene_logs)
            checks.append(
                {
                    "name": "blender_provenance_verified",
                    "passed": prov_ok,
                    "backend": prov_backend,
                }
            )

        if not all(c["passed"] for c in checks):
            report["status"] = "failed"
            OUTPUT_QUALITY_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
            raise RuntimeError(f"Quality check failed: {json.dumps(report, indent=2)}")

        report["final_video_bytes"] = OUTPUT_FINAL_MP4.stat().st_size
        report["final_video_duration_sec"] = round(video_dur, 3)

    OUTPUT_QUALITY_REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    cfg = load_config()
    report = run_quality_check(cfg)
    print(f"[quality_check] PASSED | Duration: {report.get('final_video_duration_sec')}s")


if __name__ == "__main__":
    main()
