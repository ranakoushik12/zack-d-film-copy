"""Render checkpointing, crash recovery, frame integrity validation, and render provenance."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT

CHECKPOINTS_DIR = PROJECT_ROOT / "output" / "checkpoints"
LOGS_DIR = PROJECT_ROOT / "output" / "logs"
STATE_FILE = CHECKPOINTS_DIR / "pipeline_state.json"
PROVENANCE_FILE = PROJECT_ROOT / "output" / "render_provenance.json"

_PNG_HEADER = b"\x89PNG\r\n\x1a\n"
_PNG_IEND = b"IEND\xaeB`\x82"


def is_valid_png(path: Path) -> bool:
    """Return True if path exists, is non-empty, and has valid PNG header + IEND footer."""
    if not path.is_file():
        return False
    try:
        size = path.stat().st_size
        if size < 64:
            return False
        with path.open("rb") as fh:
            head = fh.read(8)
            if head != _PNG_HEADER:
                return False
            fh.seek(max(0, size - 12))
            tail = fh.read(12)
            return _PNG_IEND in tail
    except OSError:
        return False


def prune_corrupt_frames(frames_dir: Path) -> int:
    """Delete any zero-byte or truncated frame_*.png files so Blender can re-render them cleanly."""
    if not frames_dir.exists():
        return 0
    removed = 0
    for png in sorted(frames_dir.glob("frame_*.png")):
        if not is_valid_png(png):
            try:
                png.unlink()
                removed += 1
            except OSError:
                pass
    return removed


def count_valid_frames(frames_dir: Path) -> list[Path]:
    """Return sorted valid frame_*.png files inside frames_dir."""
    if not frames_dir.exists():
        return []
    return [p for p in sorted(frames_dir.glob("frame_*.png")) if is_valid_png(p)]


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, path)


class CheckpointManager:
    """Manages atomic pipeline stage checkpoints and recovery metadata."""

    def __init__(self, state_path: Path = STATE_FILE) -> None:
        self.state_path = state_path
        self.state: dict[str, Any] = {}

    def start_or_resume(self, cfg: dict[str, Any], resume: bool) -> dict[str, Any]:
        sig = {
            "topic": cfg["video_topic"],
            "style_mode": cfg.get("style_mode", "zack_d_films"),
            "quality_profile": cfg.get("quality_profile", "production"),
            "width": int(cfg["resolution"]["width"]),
            "height": int(cfg["resolution"]["height"]),
            "fps": int(cfg["fps"]),
        }
        if resume and self.state_path.exists():
            try:
                loaded = json.loads(self.state_path.read_text(encoding="utf-8"))
                if loaded.get("signature") == sig:
                    loaded["resumed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    loaded["status"] = "running"
                    self.state = loaded
                    _atomic_write_json(self.state_path, self.state)
                    return self.state
            except (json.JSONDecodeError, OSError):
                pass

        self.state = {
            "run_id": f"run_{int(time.time())}",
            "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "running",
            "signature": sig,
            "completed_stages": [],
            "rendered_scenes": {},
            "errors": [],
        }
        _atomic_write_json(self.state_path, self.state)
        return self.state

    def is_stage_done(self, stage: str) -> bool:
        return stage in self.state.get("completed_stages", [])

    def mark_stage_done(self, stage: str, detail: dict[str, Any] | None = None) -> None:
        done = self.state.setdefault("completed_stages", [])
        if stage not in done:
            done.append(stage)
        if detail:
            self.state.setdefault("stage_details", {})[stage] = detail
        self.state["last_completed_stage"] = stage
        self.state["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _atomic_write_json(self.state_path, self.state)

    def mark_scene_rendered(self, scene_idx: int, clip_path: Path, frame_count: int, log_path: Path) -> None:
        self.state.setdefault("rendered_scenes", {})[str(scene_idx)] = {
            "clip": str(clip_path),
            "frames": frame_count,
            "log": str(log_path),
            "completed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        _atomic_write_json(self.state_path, self.state)

    def record_failure(self, stage: str, error_msg: str) -> None:
        self.state["status"] = "failed"
        self.state["failed_stage"] = stage
        self.state.setdefault("errors", []).append(
            {
                "stage": stage,
                "error": error_msg[:1500],
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        )
        _atomic_write_json(self.state_path, self.state)

    def mark_success(self) -> None:
        self.state["status"] = "completed"
        self.state["completed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        _atomic_write_json(self.state_path, self.state)


def record_render_provenance(
    backend: str,
    engine: str,
    blender_bin: str | None,
    blender_version: str | None,
    scenes: list[dict[str, Any]],
) -> Path:
    """Write output/render_provenance.json proving which renderer executed for every scene."""
    payload = {
        "backend": backend,
        "engine": engine,
        "blender_executable": blender_bin or "",
        "blender_version": blender_version or "",
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "scenes": scenes,
    }
    _atomic_write_json(PROVENANCE_FILE, payload)
    return PROVENANCE_FILE
