"""Automatic 3D explainer script generator producing output/script_data.json and script.md."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT, load_config
from src.research import OUTPUT_RESEARCH, research_topic

OUTPUT_SCRIPT_JSON = PROJECT_ROOT / "output" / "script_data.json"
OUTPUT_SCRIPT_MD = PROJECT_ROOT / "script.md"

VISUAL_PRESETS = {
    "brain": {
        "preset": "anatomy_brain",
        "accent_color": "#00E5FF",
        "character": "Textured rigged 3D human lead character beside a glowing neural brain cutaway and firing signal nodes on a bright teal studio backdrop.",
        "sfx": "Crisp whip-pan whoosh followed by a soft synaptic pulse chime.",
    },
    "heart": {
        "preset": "anatomy_heart",
        "accent_color": "#FF3B5C",
        "character": "Textured rigged 3D human lead character with a luminous anatomical chamber cutaway and pulsing arterial flow.",
        "sfx": "Deep rhythmic heartbeat thump with soft fluid whoosh.",
    },
    "space": {
        "preset": "planetary_cosmos",
        "accent_color": "#FFD86B",
        "character": "Photorealistic shaded planet, glowing solar rim, and orbiting moon suspended in a deep starfield.",
        "sfx": "Cosmic sub-bass swell with crystalline chime.",
    },
    "physics": {
        "preset": "mechanical_physics",
        "accent_color": "#FFB800",
        "character": "Textured 3D human lead character interacting with metallic bevel gears and glowing 3D force arrows.",
        "sfx": "Clean mechanical ratchet click and whip whoosh.",
    },
    "human": {
        "preset": "stylized_human",
        "accent_color": "#5ED13A",
        "character": "Textured modern 3D human character in casual jacket and jeans standing grounded on a bright teal commercial studio set.",
        "sfx": "Upbeat studio pluck and crisp camera whip whoosh.",
    },
    "energy": {
        "preset": "energy_core",
        "accent_color": "#C561E8",
        "character": "Textured 3D human lead character beside an X-ray energy core and 3D callout card.",
        "sfx": "Harmonic shimmer sweep and crisp transition whoosh.",
    },
    "cyber": {
        "preset": "timing_gate",
        "accent_color": "#00F0FF",
        "character": "Obsidian glass security terminal with glowing cyan/amber holographic scanner rings.",
        "sfx": "Keyboard click, scanner beep, and crisp transition whoosh.",
    },
    "acoustic": {
        "preset": "acoustic_wave",
        "accent_color": "#00F0FF",
        "character": "3D sculpted over-ear headphones, outer microphone array, glowing DSP chip, and colliding amber/cyan sound waves in an obsidian lab.",
        "sfx": "Soft low ambient hum that fades sharply into crisp acoustic silence on wave cancellation.",
    },
    "airplane": {
        "preset": "airplane_cabin",
        "accent_color": "#00D4FF",
        "character": "Original rigged stylized human passenger inside a detailed 3D airplane cabin interacting with headphones and reacting to ear pressure.",
        "sfx": "Soft jet cabin ambience, tray click, and clean ear-pop pressure release.",
    },
    "history": {
        "preset": "historical_courtyard",
        "accent_color": "#FFB020",
        "character": "Original rigged stylized human narrator inside a detailed stone courtyard colonnade.",
        "sfx": "Warm courtyard wind ambience and crisp transition chime.",
    },
}

CAMERA_MOVES = [
    "hook_push_arc",
    "studio_orbit_right",
    "whip_pan_zoom",
    "studio_orbit_left",
    "dramatic_push",
]


def _classify_topic_domain(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ("airplane", "plane", "cabin", "flight", "altitude", "ear pop", "ears pop")):
        return "airplane"
    if any(k in lower for k in ("headphone", "noise", "sound", "audio", "wave", "speaker", "echo", "acoustic", "decibel")):
        return "acoustic"
    if any(k in lower for k in ("password", "timing", "delay", "hacker", "login", "cyber", "encryption", "server")):
        return "cyber"
    if any(k in lower for k in ("history", "ancient", "roman", "egypt", "medieval", "empire", "castle", "century")):
        return "history"
    if any(k in lower for k in ("brain", "tickle", "sleep", "dream", "memory", "nerve", "cerebellum", "pain", "sneeze", "ear")):
        return "brain"
    if any(k in lower for k in ("heart", "blood", "lung", "breath", "stomach", "bone", "muscle", "body", "eye")):
        return "heart"
    if any(k in lower for k in ("space", "planet", "moon", "sun", "star", "black hole", "gravity", "mars", "earth", "orbit")):
        return "space"
    if any(k in lower for k in ("gear", "engine", "bridge", "car", "plane", "rocket", "force", "speed", "pressure", "water")):
        return "physics"
    if any(k in lower for k in ("atom", "light", "laser", "electric", "battery", "quantum", "magnet", "energy")):
        return "energy"
    return "human"


def _shorten_fact(fact: str, max_words: int = 18) -> str:
    """Distill a Wikipedia sentence into a complete, grammatically sound spoken sentence."""
    text = re.sub(r"\([^)]*\)", "", fact)
    text = text.replace('"', "'")
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^(In addition,|Furthermore,|However,|Moreover,|Specifically,)\s+", "", text, flags=re.I)
    words = text.split()
    if len(words) <= max_words:
        return text.rstrip(".!?") + "."
    # Prefer cutting cleanly at a clause boundary within max_words; never leave dangling words
    candidate = " ".join(words[:max_words])
    for sep in (",", ";", "—"):
        if sep in candidate:
            head = candidate.rsplit(sep, 1)[0].strip()
            if len(head.split()) >= 6:
                return head.rstrip(",;:.!? ") + "."
    return ""


def _build_scene_list(
    topic: str,
    research: dict[str, Any],
    target_duration: int,
    requested_scenes: int | str,
    style_mode: str = "zack_d_films",
) -> dict[str, Any]:
    """Deterministically craft an engaging, factual, 1-to-1 scene-mapped script."""
    domain = _classify_topic_domain(topic + " " + research.get("summary", ""))
    is_non_char = (style_mode == "non_character")

    if isinstance(requested_scenes, int):
        scene_count = requested_scenes
    else:
        if target_duration <= 14:
            scene_count = 3
        elif target_duration <= 24:
            scene_count = 4
        elif target_duration <= 40:
            scene_count = 5
        else:
            scene_count = 6

    raw_facts = [f for f in research.get("facts", []) if len(f.split()) >= 6]
    clean_topic = topic.rstrip("?!. ")

    # Craft Beat 1: MYTH / INTAKE (strictly character- & organ-free when is_non_char is True)
    if is_non_char:
        if domain == "airplane":
            hook = "As an aircraft climbs toward cruising altitude, outside air pressure drops rapidly."
        elif domain == "acoustic" and ("headphone" in clean_topic.lower() or "noise" in clean_topic.lower()):
            hook = "Noise cancelling systems do not rely on thick foam alone to block sound waves."
        elif domain == "cyber" and ("password" in clean_topic.lower() or "delay" in clean_topic.lower()):
            hook = "A wrong digital credential appears instant, yet timing gates can leak character clues."
        elif clean_topic.lower().startswith("why "):
            subject = clean_topic[4:].strip().lower()
            hook = f"Behind {subject}, an invisible physical pressure and wave system drives the effect."
        elif clean_topic.lower().startswith(("how ", "what ")):
            hook = f"Look past the surface of {clean_topic.lower()}, because precision mechanics drive every stage."
        else:
            hook = f"{clean_topic} looks simple on the surface, yet opposing physical forces drive the mechanism."
    else:
        if domain == "airplane":
            if "window" in clean_topic.lower() or "hole" in clean_topic.lower():
                hook = "Every airplane window hides a tiny hole near the bottom to stop shattering."
            else:
                hook = "When your plane climbs higher, air pressure inside the cabin drops fast."
        elif domain == "acoustic" and ("headphone" in clean_topic.lower() or "noise" in clean_topic.lower()):
            hook = "Most people think noise cancelling headphones block sound with thick foam, but they do not."
        elif domain == "cyber" and ("password" in clean_topic.lower() or "delay" in clean_topic.lower()):
            hook = "You assume a wrong password fails instantly, yet some servers leak clues one letter at a time."
        elif "tickle" in clean_topic.lower():
            hook = "You can make anyone else laugh by tickling them, yet trying it on yourself feels like nothing."
        elif clean_topic.lower().startswith("why "):
            subject = clean_topic[4:].strip().lower()
            hook = f"Most people miss what happens during {subject}, because the real trigger runs underneath."
        elif clean_topic.lower().startswith(("how ", "what ")):
            hook = f"Look past the surface of {clean_topic.lower()}, because an invisible mechanism drives everything."
        else:
            hook = f"Most people assume {clean_topic.lower()} is simple, yet the hidden mechanism is far sharper."

    # Craft Beat 2: MECHANISM / INVERSION
    body_sentences: list[str] = []
    max_words_per_sentence = 15 if target_duration <= 14 else 18
    needed_body = max(1, scene_count - 2)
    organ_or_char_words = (
        "ear", "eardrum", "brain", "heart", "skull", "skin", "yawn", "swallow",
        "person", "people", "human", "fingers", "cerebellum", "body", "blood",
        "lung", "muscle", "eye", "mouth", "jaw", "hand", "passenger", "doctor",
    )

    if is_non_char:
        if domain == "airplane":
            body_sentences.append(
                "Differential pressure builds across sealed chambers whenever external atmospheric density changes faster than airflow."
            )
        elif domain == "acoustic" and ("headphone" in clean_topic.lower() or "noise" in clean_topic.lower()):
            body_sentences.append(
                "Tiny microphones sample ambient waves, and a DSP chip builds the exact mirror-opposite waveform."
            )
        elif domain == "cyber" and ("password" in clean_topic.lower() or "delay" in clean_topic.lower()):
            body_sentences.append(
                "A mismatch halts immediately, whereas each valid character adds a measurable millisecond verification delay."
            )
        else:
            skip_patterns = (
                "middle english", "etymology", "the word ", "pronunciation",
                "in 18", "in 19", "stanley hall", "psychologist", "coined", "greek", "latin",
            )
            for fact in raw_facts:
                fl = fact.lower()
                if any(skip in fl for skip in skip_patterns):
                    continue
                if any(re.search(rf"\b{w}s?\b", fl) for w in organ_or_char_words):
                    continue
                short = _shorten_fact(fact, max_words=max_words_per_sentence)
                if short and short not in body_sentences and len(short.split()) >= 5:
                    body_sentences.append(short)
                if len(body_sentences) >= needed_body:
                    break
    else:
        if domain == "airplane":
            if "window" in clean_topic.lower() or "hole" in clean_topic.lower():
                body_sentences.append(
                    "That bleed hole sends cabin air pressure straight against the strongest outer acrylic pane."
                )
            else:
                body_sentences.append(
                    "Trapped air behind your eardrum pushes outward until the membrane stretches tight."
                )
        elif domain == "acoustic" and ("headphone" in clean_topic.lower() or "noise" in clean_topic.lower()):
            body_sentences.append(
                "Tiny microphones sample outside noise, and a processor builds the exact mirror-opposite sound wave."
            )
        elif domain == "cyber" and ("password" in clean_topic.lower() or "delay" in clean_topic.lower()):
            body_sentences.append(
                "A mismatch stops immediately, whereas each correct character adds a measurable millisecond check."
            )
        else:
            skip_patterns = (
                "middle english", "etymology", "the word ", "pronunciation",
                "in 18", "in 19", "stanley hall", "psychologist", "coined", "greek", "latin",
            )
            for fact in raw_facts:
                fl = fact.lower()
                if any(skip in fl for skip in skip_patterns):
                    continue
                short = _shorten_fact(fact, max_words=max_words_per_sentence)
                if short and short not in body_sentences and len(short.split()) >= 5:
                    body_sentences.append(short)
                if len(body_sentences) >= needed_body:
                    break

    while len(body_sentences) < needed_body:
        if domain == "acoustic":
            body_sentences.append(
                "Its peaks and valleys match the outside noise, flipped one hundred eighty degrees."
            )
        elif not is_non_char and "tickle" in clean_topic.lower():
            body_sentences.append(
                "Inside your skull, the cerebellum sends a predictive copy before your fingers touch skin."
            )
        elif domain == "cyber":
            body_sentences.append(
                "Every matching character stretches the response time by a tiny fraction of a second."
            )
        elif domain == "brain" and not is_non_char:
            body_sentences.append(
                "Inside your neural network, an internal model predicts your motion milliseconds early."
            )
        else:
            body_sentences.append(
                "Inside the apparatus, opposing forces align in real time across precision wave and valve stages."
            )

    # Craft Beat 3: PROOF / RESOLUTION
    if is_non_char:
        if domain == "airplane":
            ending = "Once equalization valves open, internal and ambient air pressures balance out cleanly in milliseconds!"
        elif domain == "acoustic":
            ending = "When those two opposite waves collide inside the acoustic chamber, they cancel into silence!"
        elif domain == "cyber":
            ending = "Timing each response exposes those millisecond gates to reveal the full sequence!"
        elif domain == "space":
            ending = "Even microscopic shifts in orbital energy reshape entire planetary trajectories over time!"
        else:
            ending = "Once those opposing physical forces reach equilibrium, the system locks into perfect stability!"
    else:
        if domain == "airplane":
            if "window" in clean_topic.lower() or "hole" in clean_topic.lower():
                ending = "So if the outer pane ever failed, the sealed middle pane remains intact to protect every passenger!"
            else:
                ending = "When you yawn or swallow, a tiny tube opens and equalizes the pressure with a pop!"
        elif domain == "acoustic":
            ending = "When those two opposite waves collide inside your ear cup, they cancel each other into silence!"
        elif domain == "cyber":
            ending = "By timing each response, an attacker reads those millisecond clues to recover the whole password!"
        elif "tickle" in clean_topic.lower():
            ending = "Because your brain predicts your own touch, it cancels the surprise signal before you feel it!"
        elif domain == "brain":
            ending = "Because the brain anticipates its own signal, the incoming shock cancels out completely!"
        elif domain == "space":
            ending = "Even microscopic shifts in orbital energy reshape entire worlds across cosmic time!"
        elif domain == "physics":
            ending = "Once those precision forces lock together, simple geometry creates extraordinary motion!"
        else:
            ending = "And that exact balance repeats quietly every single second!"

    if target_duration <= 14:
        hook = _shorten_fact(hook, max_words=16) or hook

    sentences = [hook] + body_sentences[:needed_body] + [ending]
    # Trim or expand to exact scene_count
    sentences = sentences[:scene_count]

    # Assign 3D presets per scene (strictly non-character lab presets in non_character mode)
    if domain in ("cyber", "acoustic"):
        preset_rotation = [VISUAL_PRESETS[domain]]
    elif is_non_char:
        non_char_domain = domain if domain in ("space", "physics", "energy", "cyber", "acoustic") else "physics"
        preset_rotation = [
            VISUAL_PRESETS["energy"],
            VISUAL_PRESETS[non_char_domain],
            VISUAL_PRESETS["cyber"],
        ]
    else:
        preset_rotation = [
            VISUAL_PRESETS["human"],
            VISUAL_PRESETS[domain],
            VISUAL_PRESETS["energy" if domain != "energy" else "physics"],
            VISUAL_PRESETS[domain],
            VISUAL_PRESETS["physics" if domain != "physics" else "human"],
            VISUAL_PRESETS[domain],
        ]

    # Map each scene to story-appropriate 3D environments, character actions, and camera moves
    def _env_for_scene(idx: int) -> tuple[str, str, str]:
        if is_non_char:
            return ("modern_room", "none", CAMERA_MOVES[idx % len(CAMERA_MOVES)])
        if domain == "airplane":
            if "window" in clean_topic.lower() or "hole" in clean_topic.lower():
                if idx == 0:
                    return ("outdoor_sky", "none", "tracking")
                return ("airplane_cabin", "sitting", "smooth_zoom")
            if idx == 0:
                return ("airplane_cabin", "seated_cabin_reach", "establishing_push")
            if idx == len(sentences) - 1:
                return ("airplane_cabin", "expression_ear_react", "closeup_reaction")
            return ("anatomical_interior", "anatomical_cutaway", "cutaway_push")
        if domain == "space":
            return ("space_cosmos", "none", CAMERA_MOVES[idx % len(CAMERA_MOVES)])
        if domain == "history":
            return ("historical_courtyard", "standing_explain", CAMERA_MOVES[idx % len(CAMERA_MOVES)])
        if domain in ("brain", "heart") and idx > 0 and idx < len(sentences) - 1:
            return ("anatomical_interior", "anatomical_cutaway", "cutaway_push")
        return ("modern_room", "standing_explain", CAMERA_MOVES[idx % len(CAMERA_MOVES)])

    scenes: list[dict[str, Any]] = []
    for idx, sentence in enumerate(sentences):
        visual = preset_rotation[idx % len(preset_rotation)]
        env_name, char_action, cam = _env_for_scene(idx)
        role = "Opening Hook" if idx == 0 else ("Ending Reveal" if idx == len(sentences) - 1 else f"Mechanism Step {idx}")

        if is_non_char:
            char_desc = "Non-character mechanism visualization (3D devices, waves, telemetry panels)."
        elif env_name == "anatomical_interior":
            char_desc = "Anatomical 3D interior cutaway with translucent membrane, neural paths, and pressure particles."
        else:
            char_desc = "Original rigged stylized human hero (sculpted face, expressive eyes, 5-finger hands, casual jacket & jeans)."

        if is_non_char:
            if idx == 0:
                anim = "Orbital telemetry rings lock onto glowing core with smooth kinetic camera push."
                vis_desc = "Obsidian holographic laboratory stage with glowing cyan and amber telemetry rings."
                prop_label = "ALTITUDE DROP" if domain == "airplane" else ("+85 dB NOISE" if domain == "acoustic" else "INTAKE")
            elif idx == len(sentences) - 1:
                anim = "Macro lock-in reveals stabilized energy core and final equilibrium telemetry proof."
                vis_desc = "Macro 3D laboratory sweep across stabilized telemetry rings and pressure gauge."
                prop_label = "BALANCED" if domain == "airplane" else ("0 dB CANCELLED" if domain == "acoustic" else "EQUILIBRIUM")
            else:
                anim = "Cross-section telemetry waves and force vectors pulse cleanly to narration."
                vis_desc = "Obsidian 3D physics core showing opposing wave and differential pressure telemetry."
                prop_label = "VALVE PRESSURE" if domain == "airplane" else ("ANTI-WAVE -85 dB" if domain == "acoustic" else f"STAGE {idx}")
        elif idx == 0:
            anim = f"Character enters {env_name} action ({char_action}) with kinetic camera push."
            vis_desc = f"Detailed 3D {env_name.replace('_', ' ')} environment with volumetric-style lighting and depth of field."
            prop_label = "CABIN DROP" if domain == "airplane" else ("+85 dB NOISE" if domain == "acoustic" else "INTAKE")
        elif idx == len(sentences) - 1:
            anim = f"Close-up reaction ({char_action}) with facial shape-key expression and prop interaction."
            vis_desc = f"Close-up 3D {env_name.replace('_', ' ')} reveal with natural blinking and brow/jaw expression."
            prop_label = "EQUALIZED" if domain == "airplane" else ("0 dB CANCELLED" if domain == "acoustic" else "PROOF")
        else:
            anim = f"Focused scientific demonstration ({char_action}) synchronized to narration."
            vis_desc = f"Detailed 3D {env_name.replace('_', ' ')} cross-section showing internal physical forces."
            prop_label = "PRESSURE" if domain == "airplane" else ("ANTI-WAVE -85 dB" if domain == "acoustic" else f"STEP {idx}")

        scenes.append(
            {
                "scene_number": idx + 1,
                "role": role,
                "narration": sentence,
                "style_mode": style_mode,
                "environment": env_name,
                "character_action": char_action,
                "visual_preset": visual["preset"],
                "accent_color": visual["accent_color"],
                "visual_description": vis_desc,
                "camera_movement": cam,
                "character_description": char_desc,
                "animation_instructions": anim,
                "sound_effect": visual["sfx"],
                "prop_label": prop_label,
                "label_3d": prop_label,
            }
        )

    title = f"{clean_topic} — Explained in 3D"
    return {
        "title": title,
        "topic": topic,
        "domain": domain,
        "opening_hook": sentences[0],
        "ending": sentences[-1],
        "full_narration": " ".join(sentences),
        "scenes": scenes,
    }


def _try_optional_free_llm(
    topic: str,
    research: dict[str, Any],
    target_duration: int,
    scene_count: int,
    style_mode: str = "zack_d_films",
) -> dict[str, Any] | None:
    """Optionally use a user-provided free Gemini API key if present in environment."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.0-flash:generateContent?key={api_key}"
    )
    if style_mode == "non_character":
        style_rule = (
            "Tell the story strictly using physical mechanisms, devices, waves, forces, or engineering — "
            "ZERO human characters and ZERO human body organs/anatomy. "
            "Use visual_preset from: acoustic_wave, mechanical_physics, energy_core, planetary_cosmos, timing_gate."
        )
    else:
        style_rule = (
            "You may include an original human character and anatomical/environmental cutaways. "
            "Use visual_preset from: stylized_human, anatomy_brain, anatomy_heart, planetary_cosmos, mechanical_physics, energy_core."
        )
    prompt = (
        f"Write an original, punchy {target_duration}-second 3D explainer short script on '{topic}'. "
        f"{style_rule} "
        f"Return STRICT JSON with keys: title, opening_hook, ending, scenes (list of {scene_count} objects, "
        "each with narration (1 short sentence), visual_preset, visual_description, "
        "camera_movement (dolly_in, orbit_right, pan_up, orbit_left, dramatic_push), "
        "character_description, animation_instructions, sound_effect). "
        f"Use these verified facts: {json.dumps(research.get('facts', [])[:5])}"
    )
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        text = raw["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        scenes = parsed.get("scenes", [])
        if not scenes:
            return None
        for idx, s in enumerate(scenes, start=1):
            s["scene_number"] = idx
            s.setdefault("role", f"Scene {idx}")
            s.setdefault("accent_color", "#00D4FF")
            s.setdefault("label_3d", f"0{idx}")
        parsed["topic"] = topic
        parsed["full_narration"] = " ".join(s["narration"].strip() for s in scenes)
        return parsed
    except Exception:
        return None


def render_script_markdown(script_data: dict[str, Any], cfg: dict[str, Any], sources: list[dict[str, str]]) -> str:
    """Format the complete script.md operating artifact."""
    lines = [
        f"# {script_data['title']}",
        "",
        "## Video Metadata",
        f"- **Video Title:** {script_data['title']}",
        f"- **Video Topic:** {script_data['topic']}",
        f"- **Target Audience:** {cfg['target_audience']}",
        f"- **Target Video Duration:** ~{cfg['video_duration_sec']} seconds ({cfg['aspect_ratio']} @ {cfg['resolution']['width']}x{cfg['resolution']['height']}, {cfg['fps']} fps)",
        f"- **TTS Voice:** {cfg['tts_voice']} (speed {cfg['speech_speed']}x)",
        "",
        "## Opening Hook",
        f"> {script_data['opening_hook']}",
        "",
        "## Complete Narration",
        script_data["full_narration"],
        "",
        "## Scene-by-Scene Breakdown",
        "_Every narration sentence maps 1-to-1 to a rendered 3D scene._",
        "",
    ]

    for sc in script_data["scenes"]:
        lines.extend(
            [
                f"### Scene {sc['scene_number']}: {sc['role']}",
                f"- **Narration Sentence:** \"{sc['narration']}\"",
                f"- **3D Preset:** `{sc['visual_preset']}` (Accent `{sc['accent_color']}`)",
                f"- **Visual Description:** {sc['visual_description']}",
                f"- **Camera Movement:** `{sc['camera_movement']}`",
                f"- **Character / Subject Description:** {sc['character_description']}",
                f"- **Animation Instructions:** {sc['animation_instructions']}",
                f"- **Sound Effect Instructions:** {sc['sound_effect']}",
                "",
            ]
        )

    lines.extend(
        [
            "## Ending",
            f"> {script_data['ending']}",
            "",
            "## Sources for Factual Claims",
        ]
    )
    for src in sources:
        lines.append(f"- [{src['title']}]({src['url']}) ({src.get('provider', 'Reference')})")
    lines.append("")
    return "\n".join(lines)


def generate_script(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate script_data.json and script.md from config and research."""
    cfg = cfg or load_config()
    if OUTPUT_RESEARCH.exists():
        research = json.loads(OUTPUT_RESEARCH.read_text(encoding="utf-8"))
        if research.get("topic") != cfg["video_topic"]:
            research = research_topic(cfg["video_topic"])
    else:
        research = research_topic(cfg["video_topic"])

    num_scenes = cfg["number_of_scenes"]
    target_scenes = num_scenes if isinstance(num_scenes, int) else (3 if cfg["video_duration_sec"] <= 14 else 5)

    script_data = _try_optional_free_llm(
        cfg["video_topic"],
        research,
        cfg["video_duration_sec"],
        target_scenes,
        style_mode=cfg.get("style_mode", "zack_d_films"),
    )
    if script_data is None:
        script_data = _build_scene_list(
            cfg["video_topic"],
            research,
            cfg["video_duration_sec"],
            num_scenes,
            style_mode=cfg.get("style_mode", "zack_d_films"),
        )

    script_data["sources"] = research.get("sources", [])
    script_data["target_audience"] = cfg["target_audience"]
    script_data["target_duration_sec"] = cfg["video_duration_sec"]

    OUTPUT_SCRIPT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_SCRIPT_JSON.write_text(json.dumps(script_data, indent=2), encoding="utf-8")

    md_text = render_script_markdown(script_data, cfg, script_data["sources"])
    OUTPUT_SCRIPT_MD.write_text(md_text, encoding="utf-8")
    return script_data


def sync_script_data_from_markdown(script_md_path: Path = OUTPUT_SCRIPT_MD) -> dict[str, Any]:
    """Parse user-edited script.md back into output/script_data.json for fresh CI runs."""
    if not script_md_path.exists():
        raise FileNotFoundError(f"Missing {script_md_path}. Run generate_script.py first.")

    text = script_md_path.read_text(encoding="utf-8")
    title_m = re.search(r"^#\s+(.+)$", text, flags=re.M)
    topic_m = re.search(r"-\s+\*\*Video Topic:\*\*\s+(.+)$", text, flags=re.M)

    scene_blocks = re.split(r"^###\s+Scene\s+(\d+):\s*(.+)$", text, flags=re.M)
    scenes: list[dict[str, Any]] = []
    # scene_blocks[0] is header, then groups of (num, role, body)
    for i in range(1, len(scene_blocks), 3):
        if i + 2 >= len(scene_blocks):
            break
        num = int(scene_blocks[i])
        role = scene_blocks[i + 1].strip()
        body = scene_blocks[i + 2]

        narr_m = re.search(r'-\s+\*\*Narration Sentence:\*\*\s+"(.+)"$', body, flags=re.M)
        preset_m = re.search(r'-\s+\*\*3D Preset:\*\*\s+`([^`]+)`\s*\(Accent\s+`([^`]+)`\)', body)
        cam_m = re.search(r'-\s+\*\*Camera Movement:\*\*\s+`([^`]+)`', body)
        vis_m = re.search(r'-\s+\*\*Visual Description:\*\*\s+(.+)$', body, flags=re.M)
        char_m = re.search(r'-\s+\*\*Character / Subject Description:\*\*\s+(.+)$', body, flags=re.M)
        anim_m = re.search(r'-\s+\*\*Animation Instructions:\*\*\s+(.+)$', body, flags=re.M)
        sfx_m = re.search(r'-\s+\*\*Sound Effect Instructions:\*\*\s+(.+)$', body, flags=re.M)
        prop_m = re.search(r'-\s+\*\*Prop Label:\*\*\s+(.+)$', body, flags=re.M)

        if not narr_m:
            continue
        scenes.append(
            {
                "scene_number": num,
                "role": role,
                "narration": narr_m.group(1).strip(),
                "visual_preset": preset_m.group(1) if preset_m else "stylized_human",
                "accent_color": preset_m.group(2) if preset_m else "#00D4FF",
                "camera_movement": cam_m.group(1) if cam_m else "dolly_in",
                "visual_description": vis_m.group(1).strip() if vis_m else "",
                "character_description": char_m.group(1).strip() if char_m else "",
                "animation_instructions": anim_m.group(1).strip() if anim_m else "",
                "sound_effect": sfx_m.group(1).strip() if sfx_m else "",
                "prop_label": prop_m.group(1).strip() if prop_m else f"STEP {num}",
                "label_3d": f"0{num}",
            }
        )

    if not scenes:
        raise ValueError("Could not parse any scenes from script.md. Check Narration Sentence formatting.")

    payload = {
        "title": title_m.group(1).strip() if title_m else "Custom 3D Explainer",
        "topic": topic_m.group(1).strip() if topic_m else "Custom Topic",
        "opening_hook": scenes[0]["narration"],
        "ending": scenes[-1]["narration"],
        "full_narration": " ".join(s["narration"] for s in scenes),
        "scenes": scenes,
    }
    OUTPUT_SCRIPT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_SCRIPT_JSON.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    cfg = load_config()
    data = generate_script(cfg)
    print(f"[generate_script] Title: {data['title']} | Scenes: {len(data['scenes'])}")


if __name__ == "__main__":
    main()
