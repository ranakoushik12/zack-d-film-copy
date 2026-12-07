"""Script object checker and procedural 3D object blueprint generator.

Reads output/script_data.json (and output/scene_timings.json if present), inspects every scene's
narration and visual description for physical objects/mechanisms, maps known objects to dedicated
Three.js & Blender 3D builders, and synthesizes compound 3D primitive blueprints for any newly
encountered objects so every object mentioned in the script is actually built and rendered.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT, load_config
from src.generate_script import OUTPUT_SCRIPT_JSON

OUTPUT_OBJECT_MANIFEST = PROJECT_ROOT / "output" / "object_manifest.json"
OUTPUT_SCENE_TIMINGS = PROJECT_ROOT / "output" / "scene_timings.json"

# Canonical object types with dedicated builders in web_renderer/geometry.js and blender/object_builders.py
OBJECT_CATALOG: dict[str, dict[str, Any]] = {
    "aircraft": {
        "keywords": ["aircraft", "airplane", "plane", "jet", "fuselage", "wing", "wings", "drone", "helicopter"],
        "animation": "climb_pitch",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "submarine": {
        "keywords": ["submarine", "submersible", "u-boat", "periscope", "torpedo", "hull"],
        "animation": "sub_glide",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "ship": {
        "keywords": ["ship", "boat", "vessel", "yacht", "ferry"],
        "animation": "sub_glide",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "car": {
        "keywords": ["car", "vehicle", "truck", "train", "bus", "wheel"],
        "animation": "grounded_slide",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "pressure_chamber": {
        "keywords": ["chamber", "chambers", "differential pressure", "sealed", "capsule", "tank", "pockets"],
        "animation": "pressure_pulse",
        "non_character_ok": True,
        "blender_skip_envs": ["anatomical_interior"],
    },
    "equalization_valve": {
        "keywords": ["valve", "valves", "equalization", "equalize", "outflow", "airflow", "vent"],
        "animation": "valve_open",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "headphones": {
        "keywords": ["headphone", "headphones", "earcup", "ear cup", "earcups", "headset"],
        "animation": "orbit_bob",
        "non_character_ok": True,
        "blender_skip_envs": ["airplane_cabin"],
    },
    "mouse": {
        "keywords": ["mouse", "trackpad", "cursor"],
        "animation": "grounded_slide",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "keyboard": {
        "keywords": ["keyboard", "keycaps", "typing"],
        "animation": "grounded_static",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "computer": {
        "keywords": ["computer", "pc", "desktop", "laptop", "computer monitor", "workstation"],
        "animation": "grounded_static",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "microphone": {
        "keywords": ["microphone", "microphones", "mic", "mics", "sensor"],
        "animation": "pulse_core",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "dsp_chip": {
        "keywords": ["processor", "chip", "dsp", "inverter", "circuit", "microchip"],
        "animation": "spin_y",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "sound_wave": {
        "keywords": ["sound wave", "waveform", "anti-wave", "waves", "wave", "frequency"],
        "animation": "wave_oscillate",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "server_rack": {
        "keywords": ["server", "servers", "password", "credential", "timing gate", "network"],
        "animation": "pulse_core",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "rocket": {
        "keywords": ["rocket", "spacecraft", "thruster", "booster", "shuttle"],
        "animation": "climb_pitch",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "planet": {
        "keywords": ["planet", "earth", "world", "moon", "orbital", "orbit"],
        "animation": "spin_y",
        "non_character_ok": True,
        "blender_skip_envs": ["space_cosmos"],
    },
    "gear": {
        "keywords": ["gear", "gears", "turbine", "rotor", "motor", "engine", "wheel", "piston"],
        "animation": "spin_z",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "battery": {
        "keywords": ["battery", "voltage", "capacitor", "electrode", "charge"],
        "animation": "pulse_core",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "lock": {
        "keywords": ["lock", "vault", "padlock", "shield"],
        "animation": "orbit_bob",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "clock": {
        "keywords": ["clock", "timer", "watch", "millisecond", "stopwatch"],
        "animation": "spin_z",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "bottle": {
        "keywords": ["bottle", "flask", "container", "cup"],
        "animation": "orbit_bob",
        "non_character_ok": True,
        "blender_skip_envs": [],
    },
    "eardrum": {
        "keywords": ["eardrum", "membrane", "cochlea", "ossicle"],
        "animation": "pressure_pulse",
        "non_character_ok": False,
        "blender_skip_envs": ["anatomical_interior"],
    },
    "brain": {
        "keywords": ["brain", "cerebellum", "neuron", "neural", "synapse"],
        "animation": "pulse_core",
        "non_character_ok": False,
        "blender_skip_envs": ["anatomical_interior"],
    },
    "heart": {
        "keywords": ["heart", "artery", "ventricle", "heartbeat"],
        "animation": "pressure_pulse",
        "non_character_ok": False,
        "blender_skip_envs": ["anatomical_interior"],
    },
}

_STOP_NOUNS = {
    "system", "mechanism", "process", "way", "time", "second", "seconds", "stage",
    "scene", "surface", "inside", "outside", "air", "sound", "noise", "force",
    "forces", "energy", "density", "altitude", "pressure", "motion", "geometry",
    "effect", "result", "reason", "climax", "drop", "pop", "silence", "balance",
    "proof", "clue", "clues", "letter", "character", "flow", "airflow", "change",
    "fraction", "millisecond", "milliseconds", "cruising", "internal", "external",
    "climbs", "drops", "opens", "closes", "pushes", "pulls", "deep", "optical",
    "wireless", "tiny", "fast", "clean", "sealed", "thick", "exact", "wrong",
    "real", "high", "low", "big", "small", "great", "right", "left", "first",
    "whole", "entire", "single", "other", "same", "next", "hidden", "invisible",
    "sharp", "sharper", "acoustic", "ambient", "outside", "internal", "external",
    "crisp", "bright", "dark", "soft", "loud", "quiet", "runway", "sky", "ground",
    "ocean", "water", "land", "sea",
}

_IGNORED_ORGAN_WORDS = {
    "ear", "ears", "eardrum", "brain", "heart", "skull", "skin", "lung", "lungs",
    "stomach", "hand", "hands", "finger", "fingers", "jaw", "mouth", "eye", "eyes",
    "body", "person", "people", "human", "passenger", "doctor", "face", "head",
}


def _synthesize_compound_blueprint(noun: str, accent_hex: str = "#00F0FF") -> dict[str, Any]:
    """Deterministically construct a compound 3D primitive blueprint for any newly seen object noun."""
    seed = int(hashlib.sha256(noun.encode("utf-8")).hexdigest()[:8], 16)
    shapes = ["cylinder", "box", "icosahedron", "torus", "cone"]
    body_shape = shapes[seed % 3]
    cap_shape = shapes[(seed >> 4) % len(shapes)]
    ring_enabled = (seed % 2 == 0)

    parts: list[dict[str, Any]] = [
        {
            "shape": body_shape,
            "pos": [0.0, 0.0, 0.0],
            "scale": [0.85, 0.75, 0.85],
            "rot": [0.0, 0.0, 0.0],
            "color": "#8D99AE",
            "metallic": 0.72,
            "roughness": 0.28,
        },
        {
            "shape": cap_shape,
            "pos": [0.0, 0.58, 0.0],
            "scale": [0.46, 0.36, 0.46],
            "rot": [0.0, 0.0, 0.0],
            "color": accent_hex,
            "emissive": accent_hex,
            "emissive_intensity": 1.1,
            "metallic": 0.4,
            "roughness": 0.22,
        },
    ]
    if ring_enabled:
        parts.append(
            {
                "shape": "torus",
                "pos": [0.0, 0.0, 0.0],
                "scale": [1.05, 1.05, 1.05],
                "rot": [1.57, 0.0, 0.0],
                "color": "#FFB020",
                "emissive": "#FFB020",
                "emissive_intensity": 0.8,
                "metallic": 0.85,
                "roughness": 0.2,
            }
        )

    return {
        "object_id": re.sub(r"[^a-z0-9_]+", "_", noun.lower()).strip("_") or "custom_device",
        "source": "auto_compound",
        "label": noun.upper(),
        "animation": "orbit_bob",
        "parts": parts,
    }


_ADJECTIVES = "(?:tiny|small|large|sealed|metal|steel|wooden|glass|wireless|glowing|spinning|thick|thin|hollow|heavy)"

def _extract_unknown_nouns(text: str, is_non_char: bool, matched_terms: dict[str, list[str]]) -> list[str]:
    """Find candidate physical nouns after articles (or known material adjectives) not covered by OBJECT_CATALOG."""
    found: list[str] = []
    # Match "a/an/the <noun>" or "a/an/the <adj> <noun>" without swallowing verbs after known nouns
    pattern = rf"\b(?:a|an|the)\s+(?:{_ADJECTIVES}\s+)?([a-z]{{3,16}})\b"
    matches = re.findall(pattern, text.lower())
    known_words = {kw for meta in OBJECT_CATALOG.values() for kw in meta["keywords"]}
    already_hit = {term for terms in matched_terms.values() for term in terms}
    for word in matches:
        if word in _STOP_NOUNS or word in known_words or word in already_hit:
            continue
        if is_non_char and word in _IGNORED_ORGAN_WORDS:
            continue
        if word.endswith(("ing", "ed", "ly", "er", "est", "tion", "ness", "ment", "ous", "ive", "ic", "al")):
            continue
        if word not in found:
            found.append(word)
    return found[:2]


def analyze_scene_objects(scene: dict[str, Any], style_mode: str = "zack_d_films") -> dict[str, Any]:
    """Inspect a single script scene and produce concrete 3D object blueprints to build/render."""
    is_non_char = (style_mode == "non_character")
    env_name = scene.get("environment", "modern_room")
    text = " ".join(
        [
            str(scene.get("narration", "")),
            str(scene.get("prop_label", "")),
            str(scene.get("visual_description", "")),
        ]
    ).lower()

    matched_ids: list[str] = []
    matched_terms: dict[str, list[str]] = {}
    blueprints: list[dict[str, Any]] = []

    for obj_id, meta in OBJECT_CATALOG.items():
        if is_non_char and not meta["non_character_ok"]:
            continue
        hits = [kw for kw in meta["keywords"] if re.search(rf"\b{re.escape(kw)}\b", text)]
        if hits:
            matched_ids.append(obj_id)
            matched_terms[obj_id] = hits
            blueprints.append(
                {
                    "object_id": obj_id,
                    "source": "builtin",
                    "matched_terms": hits,
                    "animation": meta["animation"],
                    "blender_skip": env_name in meta.get("blender_skip_envs", []),
                }
            )

    # Synthesize compound blueprints for any newly mentioned concrete objects
    for noun in _extract_unknown_nouns(str(scene.get("narration", "")), is_non_char=is_non_char, matched_terms=matched_terms):
        if any(noun in b.get("object_id", "") for b in blueprints):
            continue
        bp = _synthesize_compound_blueprint(noun, accent_hex=str(scene.get("accent_color", "#00F0FF")))
        matched_ids.append(bp["object_id"])
        matched_terms[bp["object_id"]] = [noun]
        blueprints.append(bp)

    # Guarantee at least one explicit physical subject object per scene
    if not blueprints:
        fallback_id = "pressure_chamber" if is_non_char else "gear"
        blueprints.append(
            {
                "object_id": fallback_id,
                "source": "builtin_fallback",
                "matched_terms": [],
                "animation": OBJECT_CATALOG[fallback_id]["animation"],
                "blender_skip": False,
            }
        )
        matched_ids.append(fallback_id)

    return {
        "scene_number": int(scene.get("scene_number", 1)),
        "scene_objects": matched_ids,
        "matched_terms": matched_terms,
        "object_blueprints": blueprints,
    }


def plan_and_build_script_objects(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check script_data.json for objects, write output/object_manifest.json, and enrich pipeline JSONs."""
    cfg = cfg or load_config()
    if not OUTPUT_SCRIPT_JSON.exists():
        raise FileNotFoundError("Missing output/script_data.json. Run generate_script.py first.")

    style_mode = cfg.get("style_mode", "zack_d_films")
    script_data = json.loads(OUTPUT_SCRIPT_JSON.read_text(encoding="utf-8"))

    manifest_scenes: list[dict[str, Any]] = []
    all_objects: list[str] = []
    for scene in script_data.get("scenes", []):
        info = analyze_scene_objects(scene, style_mode=style_mode)
        scene["scene_objects"] = info["scene_objects"]
        scene["object_blueprints"] = info["object_blueprints"]
        manifest_scenes.append(info)
        for oid in info["scene_objects"]:
            if oid not in all_objects:
                all_objects.append(oid)

    OUTPUT_SCRIPT_JSON.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

    # Sync into output/scene_timings.json if it already exists so web_renderer picks it up immediately
    if OUTPUT_SCENE_TIMINGS.exists():
        timings = json.loads(OUTPUT_SCENE_TIMINGS.read_text(encoding="utf-8"))
        by_num = {m["scene_number"]: m for m in manifest_scenes}
        for ts in timings.get("scenes", []):
            num = int(ts.get("scene_number", 0))
            if num in by_num:
                ts["scene_objects"] = by_num[num]["scene_objects"]
                ts["object_blueprints"] = by_num[num]["object_blueprints"]
        OUTPUT_SCENE_TIMINGS.write_text(json.dumps(timings, indent=2), encoding="utf-8")

    manifest = {
        "topic": script_data.get("topic", cfg.get("video_topic", "")),
        "style_mode": style_mode,
        "unique_objects": all_objects,
        "scenes": manifest_scenes,
    }
    OUTPUT_OBJECT_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_OBJECT_MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    cfg = load_config()
    manifest = plan_and_build_script_objects(cfg)
    print(
        f"[script_objects] Verified {len(manifest['scenes'])} scenes | "
        f"Objects to render: {manifest['unique_objects']}"
    )


if __name__ == "__main__":
    main()
