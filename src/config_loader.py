"""Configuration loader and validator for video_settings.json."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "video_settings.json"

VALID_ASPECT_RATIOS = {"9:16", "16:9", "1:1"}
VALID_QUALITY_PRESETS = {"fast", "medium", "high"}
VALID_QUALITY_PROFILES = {"preview", "production"}
VALID_STYLE_MODES = {"non_character", "zack_d_films"}
VALID_TTS_ENGINES = {"piper"}
VALID_BLENDER_ENGINES = {"THREEJS_WEBGL", "CYCLES", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"}
VALID_OUTPUT_FORMATS = {"mp4"}


class ConfigError(ValueError):
    """Raised when config/video_settings.json fails validation."""


def _validate_positive_int(value: Any, name: str, minimum: int = 1, maximum: int = 100000) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"'{name}' must be an integer, got {type(value).__name__}.")
    if value < minimum or value > maximum:
        raise ConfigError(f"'{name}' must be between {minimum} and {maximum}, got {value}.")
    return value


def _validate_positive_float(value: Any, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"'{name}' must be a number, got {type(value).__name__}.")
    fval = float(value)
    if fval < minimum or fval > maximum:
        raise ConfigError(f"'{name}' must be between {minimum} and {maximum}, got {fval}.")
    return fval


def load_config(
    config_path: str | Path | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load, apply optional overrides, and strictly validate video configuration."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.exists():
        raise ConfigError(f"Configuration file not found: {path}")

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ConfigError("Root configuration must be a JSON object.")

    # Apply environment overrides (used by GitHub Actions workflow_dispatch)
    env_topic = os.environ.get("VIDEO_TOPIC", "").strip()
    if env_topic:
        data["video_topic"] = env_topic

    env_duration = os.environ.get("VIDEO_DURATION_SEC", "").strip()
    if env_duration:
        try:
            data["video_duration_sec"] = int(env_duration)
        except ValueError as exc:
            raise ConfigError(f"VIDEO_DURATION_SEC must be an integer, got {env_duration!r}") from exc

    env_quality = os.environ.get("RENDERING_QUALITY", "").strip()
    if env_quality and env_quality != "from_config":
        data["rendering_quality"] = env_quality

    env_voice = os.environ.get("TTS_VOICE", "").strip()
    if env_voice and env_voice != "from_config":
        data["tts_voice"] = env_voice

    env_style = os.environ.get("STYLE_MODE", "").strip()
    if env_style and env_style != "from_config":
        data["style_mode"] = env_style

    env_profile = os.environ.get("QUALITY_PROFILE", "").strip()
    if env_profile and env_profile != "from_config":
        data["quality_profile"] = env_profile

    if overrides:
        for k, v in overrides.items():
            if v is not None:
                data[k] = v

    # Validate style_mode & quality_profile (supports dual-setup workflow)
    style_mode = data.get("style_mode", "zack_d_films")
    if style_mode not in VALID_STYLE_MODES:
        raise ConfigError(f"'style_mode' must be one of {sorted(VALID_STYLE_MODES)}, got {style_mode!r}.")
    data["style_mode"] = style_mode

    quality_profile = data.get("quality_profile", "production")
    if quality_profile not in VALID_QUALITY_PROFILES:
        raise ConfigError(f"'quality_profile' must be one of {sorted(VALID_QUALITY_PROFILES)}, got {quality_profile!r}.")
    data["quality_profile"] = quality_profile

    profiles = data.get("quality_profiles", {})
    if isinstance(profiles, dict) and quality_profile in profiles:
        prof = profiles[quality_profile]
        if "width" in prof and "height" in prof:
            data["resolution"] = {"width": int(prof["width"]), "height": int(prof["height"])}
        if "fps" in prof:
            data["fps"] = int(prof["fps"])

    explicit_engine = overrides.get("blender_engine") if overrides else None
    if style_mode == "non_character":
        data["blender_engine"] = "THREEJS_WEBGL"
    elif data.get("blender_engine") == "THREEJS_WEBGL" and explicit_engine != "THREEJS_WEBGL":
        data["blender_engine"] = "CYCLES"

    # Validate required fields
    topic = data.get("video_topic")
    if not isinstance(topic, str) or len(topic.strip()) < 3:
        raise ConfigError("'video_topic' must be a non-empty string (at least 3 characters).")
    data["video_topic"] = topic.strip()

    data["video_duration_sec"] = _validate_positive_int(
        data.get("video_duration_sec"), "video_duration_sec", minimum=5, maximum=180
    )

    aspect = data.get("aspect_ratio")
    if aspect not in VALID_ASPECT_RATIOS:
        raise ConfigError(f"'aspect_ratio' must be one of {sorted(VALID_ASPECT_RATIOS)}, got {aspect!r}.")

    res = data.get("resolution")
    if not isinstance(res, dict):
        raise ConfigError("'resolution' must be an object with 'width' and 'height'.")
    width = _validate_positive_int(res.get("width"), "resolution.width", minimum=240, maximum=3840)
    height = _validate_positive_int(res.get("height"), "resolution.height", minimum=240, maximum=3840)
    if width % 2 != 0 or height % 2 != 0:
        raise ConfigError("Resolution width and height must be even numbers for H.264 encoding.")
    data["resolution"] = {"width": width, "height": height}

    data["fps"] = _validate_positive_int(data.get("fps"), "fps", minimum=12, maximum=60)

    tts_engine = data.get("tts_engine", "piper")
    if tts_engine not in VALID_TTS_ENGINES:
        raise ConfigError(f"'tts_engine' must be one of {sorted(VALID_TTS_ENGINES)}, got {tts_engine!r}.")
    data["tts_engine"] = tts_engine

    tts_voice = data.get("tts_voice")
    if not isinstance(tts_voice, str) or not tts_voice.strip():
        raise ConfigError("'tts_voice' must be a non-empty Piper voice name (e.g. 'en_US-joe-medium').")
    data["tts_voice"] = tts_voice.strip()

    data["speech_speed"] = _validate_positive_float(
        data.get("speech_speed", 1.0), "speech_speed", minimum=0.5, maximum=2.0
    )

    data["pause_between_sentences_ms"] = _validate_positive_int(
        data.get("pause_between_sentences_ms", 180), "pause_between_sentences_ms", minimum=0, maximum=2000
    )

    subtitles = data.get("subtitles", {})
    if not isinstance(subtitles, dict):
        raise ConfigError("'subtitles' must be an object.")
    data["subtitles"] = {
        "enabled": bool(subtitles.get("enabled", True)),
        "burn_in": bool(subtitles.get("burn_in", True)),
        "export_srt": bool(subtitles.get("export_srt", True)),
        "highlight_active_word": bool(subtitles.get("highlight_active_word", True)),
        "font_size": _validate_positive_int(subtitles.get("font_size", 58), "subtitles.font_size", 16, 140),
        "primary_color": str(subtitles.get("primary_color", "#FFFFFF")),
        "highlight_color": str(subtitles.get("highlight_color", "#FFD400")),
        "outline_width": _validate_positive_int(subtitles.get("outline_width", 4), "subtitles.outline_width", 0, 10),
        "margin_bottom": _validate_positive_int(subtitles.get("margin_bottom", 360), "subtitles.margin_bottom", 20, 900),
    }

    quality = data.get("rendering_quality", "fast")
    if quality not in VALID_QUALITY_PRESETS:
        raise ConfigError(f"'rendering_quality' must be one of {sorted(VALID_QUALITY_PRESETS)}, got {quality!r}.")
    data["rendering_quality"] = quality

    blender_engine = data.get("blender_engine", "CYCLES")
    if blender_engine not in VALID_BLENDER_ENGINES:
        raise ConfigError(f"'blender_engine' must be one of {sorted(VALID_BLENDER_ENGINES)}, got {blender_engine!r}.")
    data["blender_engine"] = blender_engine

    req_blender = bool(data.get("require_blender_for_production", True))
    data["require_blender_for_production"] = req_blender
    if style_mode == "zack_d_films" and req_blender and blender_engine == "THREEJS_WEBGL":
        raise ConfigError("Blender is required as the primary production renderer for 'zack_d_films' mode.")

    num_scenes = data.get("number_of_scenes", "auto")
    if num_scenes != "auto":
        data["number_of_scenes"] = _validate_positive_int(num_scenes, "number_of_scenes", minimum=2, maximum=20)

    output_format = data.get("output_format", "mp4")
    if output_format not in VALID_OUTPUT_FORMATS:
        raise ConfigError(f"'output_format' must be one of {sorted(VALID_OUTPUT_FORMATS)}, got {output_format!r}.")
    data["output_format"] = output_format

    data["target_audience"] = str(data.get("target_audience", "Curious short-form science viewers")).strip()
    return data


if __name__ == "__main__":
    cfg = load_config()
    print(json.dumps(cfg, indent=2))
