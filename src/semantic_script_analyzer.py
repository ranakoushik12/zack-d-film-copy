"""Module 1: Script Semantic Understanding Engine.

Analyzes any unseen script sentence (or multi-sentence list) to extract structured meaning:
1. main_subject
2. secondary_subjects
3. action
4. objects
5. location
6. time_of_day
7. emotional_context
8. physical_state_and_pose
9. required_visual_subject
10. visual_scale (full_environment | object_level | anatomical | microscopic | abstract)
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

_LOCATION_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("bedroom", ("bedroom", "bed", "mattress", "pillow", "blanket", "sleep", "asleep", "nap", "snore")),
    ("garage", ("garage", "workshop", "carport", "parked inside")),
    ("highway", ("highway", "freeway", "motorway", "expressway", "interstate", "lane", "speeding down")),
    ("city_street", ("city", "street", "downtown", "crosswalk", "intersection", "traffic light")),
    ("car_interior", ("dashboard", "steering wheel", "driver seat", "inside a car", "inside the car")),
    ("airplane_cabin", ("cabin", "tray table", "seatbelt", "eardrum", "yawn", "swallow", "passenger seat")),
    ("outdoor_sky", ("sky", "clouds", "cloud", "flying", "flies", "altitude", "cruising", "midair", "airborne", "soaring")),
    ("runway_airport", ("runway", "tarmac", "airport", "landing strip", "parked plane")),
    ("space", ("space", "orbit", "orbital", "planet", "galaxy", "solar system", "moon", "asteroid", "cosmos")),
    ("ocean_underwater", ("underwater", "submarine", "submersible", "seabed", "deep sea", "ocean floor", "coral")),
    ("ocean_surface", ("ocean", "sea", "ship", "boat", "waves", "harbor", "yacht")),
    ("microscopic_neural", ("neuron", "neurons", "axon", "axons", "dendrite", "synapse", "synapses", "brain cell", "brain cells")),
    ("anatomical_brain", ("brain activity", "neural activity", "human brain", "cerebral", "cortex", "brain")),
    ("anatomical_interior", ("heart", "artery", "lung", "lungs", "stomach", "eardrum", "bloodstream", "organ")),
    ("office_desk", ("computer", "desk", "monitor", "mouse", "keyboard", "laptop", "screen")),
    ("historical_courtyard", ("ancient", "roman", "medieval", "courtyard", "castle", "colosseum", "temple")),
]

_ACTION_PATTERNS: list[tuple[str, tuple[str, ...]]] = [
    ("sleeping", ("fall asleep", "falls asleep", "falling asleep", "asleep", "sleeping", "sleeps", "slumber", "nap")),
    ("lying_down", ("lie down", "lies down", "lying on", "lying in", "resting on")),
    ("flying", ("flying", "flies", "fly", "soaring", "gliding", "climbing", "cruising")),
    ("driving", ("driving", "drives", "drive", "cruising down", "speeding", "steering")),
    ("parked", ("parked", "park", "parks", "idling", "stationed", "stopped inside")),
    ("running", ("running", "runs", "sprinting", "jogging")),
    ("walking", ("walking", "walks", "strolling", "stepping")),
    ("falling", ("falling", "falls", "dropping", "plummeting")),
    ("jumping", ("jumping", "jumps", "leaping")),
    ("pointing", ("pointing", "points", "indicating", "gesturing toward")),
    ("holding", ("holding", "holds", "grasping", "lifting", "carrying", "picking up")),
    ("sitting", ("sitting", "sits", "seated")),
    ("thinking", ("thinking", "wondering", "pondering", "imagining")),
    ("reacting", ("reacting", "surprised", "shocked", "wincing", "amazed", "pop!")),
    ("discussing", ("discussing", "explaining", "talking about", "shows how", "examining", "looking at")),
]

_SUBJECT_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("neurons", ("neuron", "neurons", "axon", "dendrite", "synapse")),
    ("brain_cells", ("brain cell", "brain cells", "glial", "astrocyte")),
    ("brain_activity", ("brain activity", "neural activity", "brainwaves", "brain signals")),
    ("brain", ("human brain", "brain", "cortex", "cerebellum")),
    ("airplane", ("airplane", "aircraft", "plane", "jet", "airliner")),
    ("car", ("car", "sedan", "vehicle", "automobile", "truck", "suv")),
    ("submarine", ("submarine", "submersible")),
    ("rocket", ("rocket", "spacecraft", "shuttle", "spaceship")),
    ("planet", ("planet", "earth", "mars", "moon")),
    ("computer", ("computer", "laptop", "pc", "desktop", "workstation")),
    ("headphones", ("headphones", "headphone", "headset")),
    ("person", ("person", "man", "woman", "human", "someone", "passenger", "driver", "presenter", "character", "you", "people")),
]

_OBJECT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "bed": ("bed", "mattress", "pillow", "blanket"),
    "pillow": ("pillow",),
    "blanket": ("blanket", "duvet", "sheets"),
    "nightstand": ("nightstand", "bedside", "lamp"),
    "airplane": ("airplane", "aircraft", "plane", "jet"),
    "clouds": ("cloud", "clouds", "sky"),
    "car": ("car", "vehicle", "sedan", "automobile"),
    "garage": ("garage", "workbench", "garage door"),
    "highway": ("highway", "road", "freeway", "lane", "asphalt"),
    "brain": ("brain", "human brain", "brain activity"),
    "neurons": ("neuron", "neurons", "axon", "dendrite", "synapse"),
    "brain_cells": ("brain cell", "brain cells"),
    "headphones": ("headphones", "headphone"),
    "computer": ("computer", "laptop", "monitor", "desktop"),
    "mouse": ("mouse",),
    "keyboard": ("keyboard",),
    "submarine": ("submarine", "submersible"),
    "planet": ("planet", "earth", "moon"),
    "eardrum": ("eardrum", "membrane", "tube"),
    "valve": ("valve", "valves"),
    "pressure_chamber": ("chamber", "chambers"),
}


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(t)}\b", text) for t in terms)


def _try_llm_semantic_parse(sentence: str, topic: str) -> dict[str, Any] | None:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    prompt = (
        f"Analyze the 3D scene meaning of this sentence from topic '{topic}':\n\"{sentence}\"\n"
        "Return STRICT JSON with keys: main_subject, secondary_subjects (list), action, objects (list), "
        "location, time_of_day (day|night|sunset|indoor|space|underwater), emotional_context, "
        "physical_state_and_pose, required_visual_subject, "
        "visual_scale (full_environment|object_level|anatomical|microscopic|abstract)."
    )
    body = json.dumps(
        {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseMimeType": "application/json"}}
    ).encode("utf-8")
    try:
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        return json.loads(raw["candidates"][0]["content"]["parts"][0]["text"])
    except Exception:
        return None


def analyze_sentence_semantics(
    sentence: str,
    topic: str = "",
    style_mode: str = "zack_d_films",
    prev_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract all 10 semantic dimensions from any script sentence without overfitting to fixed examples."""
    llm_res = _try_llm_semantic_parse(sentence, topic)
    if isinstance(llm_res, dict) and llm_res.get("main_subject") and llm_res.get("location"):
        llm_res.setdefault("narration", sentence)
        return llm_res

    low = sentence.lower()
    topic_low = topic.lower()
    combined = f"{low} {topic_low}".strip()

    # 1 & 2. Subjects (sentence priority over background topic)
    detected_subjects: list[str] = []
    for subj, kws in _SUBJECT_KEYWORDS:
        if _has_any(low, kws):
            detected_subjects.append(subj)
    if not detected_subjects:
        for subj, kws in _SUBJECT_KEYWORDS:
            if _has_any(combined, kws):
                detected_subjects.append(subj)
                break

    if not detected_subjects:
        detected_subjects = ["person"] if style_mode == "zack_d_films" else ["device"]

    # When both person and an object/organ appear (e.g. "A person discussing the human brain")
    main_subject = detected_subjects[0]
    secondary_subjects = detected_subjects[1:]

    # 3. Action
    action = "explaining"
    for act, kws in _ACTION_PATTERNS:
        if _has_any(low, kws):
            action = act
            break
    if action == "explaining" and prev_context:
        if main_subject == prev_context.get("main_subject") and prev_context.get("action") in ("sleeping", "flying", "driving", "parked"):
            action = prev_context["action"]

    # 4. Physical objects
    objects: list[str] = []
    for obj_name, kws in _OBJECT_KEYWORDS.items():
        if _has_any(low, kws):
            objects.append(obj_name)
    if main_subject in ("airplane", "car", "submarine", "rocket", "brain", "neurons", "brain_cells", "headphones", "computer") and main_subject not in objects:
        objects.insert(0, main_subject)
    if action in ("sleeping", "lying_down") and "bed" not in objects:
        objects.extend(["bed", "pillow", "blanket"])

    # 5. Location / Environment hint (strictly sentence-driven first, then contextual continuity)
    location = ""
    for loc_name, kws in _LOCATION_PATTERNS:
        if _has_any(low, kws):
            location = loc_name
            break

    if not location:
        if action == "sleeping":
            location = "bedroom"
        elif main_subject == "airplane":
            location = "runway_airport" if action == "parked" else "outdoor_sky"
        elif main_subject == "car":
            if action == "parked":
                location = "garage"
            elif action == "driving":
                location = "highway"
            else:
                location = "city_street"
        elif main_subject == "submarine":
            location = "ocean_underwater"
        elif main_subject == "planet":
            location = "space"
        elif main_subject == "brain_activity":
            location = "anatomical_brain"
        elif main_subject == "brain":
            location = "modern_room" if ("person" in detected_subjects or action == "discussing") else "anatomical_brain"
        elif main_subject in ("neurons", "brain_cells"):
            location = "microscopic_neural"
        elif prev_context and prev_context.get("location"):
            location = str(prev_context["location"])
        else:
            location = "modern_room"

    # Special semantic override: a person + parked car in garage vs driving car on highway
    if "car" in detected_subjects or "car" in objects:
        if _has_any(low, ("garage", "carport")):
            location = "garage"
            action = "parked" if action == "explaining" else action
        elif _has_any(low, ("highway", "freeway", "expressway")):
            location = "highway"
            action = "driving" if action == "explaining" else action

    # 6. Time of day
    if _has_any(low, ("night", "midnight", "sleep", "asleep", "bedroom", "moon", "moonlight")):
        time_of_day = "night"
    elif _has_any(low, ("sunset", "dusk", "evening")):
        time_of_day = "sunset"
    elif location == "space":
        time_of_day = "space"
    elif location == "ocean_underwater":
        time_of_day = "underwater"
    else:
        time_of_day = "day"

    # 7. Emotional context
    if action == "sleeping" or _has_any(low, ("calm", "peaceful", "quiet", "relax")):
        emotional_context = "calm"
    elif _has_any(low, ("pop", "shocked", "surprised", "suddenly", "fast", "drops")):
        emotional_context = "surprised"
    elif _has_any(low, ("think", "discuss", "brain", "question", "why", "how")):
        emotional_context = "curious"
    else:
        emotional_context = "focused"

    # 8. Physical state & character pose
    has_character = (style_mode == "zack_d_films") and (
        "person" in detected_subjects
        or action in ("sleeping", "lying_down", "talking", "discussing", "pointing", "holding", "walking", "running", "sitting", "thinking", "reacting")
        or location in ("bedroom", "airplane_cabin", "modern_room", "historical_courtyard")
    )
    if not has_character:
        pose = "none"
    elif action == "sleeping":
        pose = "sleeping_side" if "side" in low else "sleeping_back"
    elif action == "lying_down":
        pose = "lying_back"
    elif location == "car_interior" or (main_subject == "person" and action == "driving"):
        pose = "seated_driving"
    elif location == "airplane_cabin":
        pose = "expression_ear_react" if emotional_context == "surprised" else "seated_cabin_reach"
    elif "brain" in detected_subjects or "brain" in objects:
        pose = "pointing_subject"
    elif action in ("walking", "running", "sitting", "pointing", "holding", "thinking", "reacting"):
        pose = action
    else:
        pose = "standing_explain"

    # 9. Visual scale
    if main_subject in ("neurons", "brain_cells") or location == "microscopic_neural":
        visual_scale = "microscopic"
    elif location in ("anatomical_brain", "anatomical_interior") or (main_subject in ("brain", "brain_activity") and not has_character):
        visual_scale = "anatomical"
    elif main_subject in ("headphones", "computer", "mouse", "keyboard", "valve", "pressure_chamber") and location in ("office_desk", "modern_room"):
        visual_scale = "object_level"
    else:
        visual_scale = "full_environment"

    # 10. Required visual subject
    if action == "sleeping" or location == "bedroom":
        required_visual = "character_sleeping_on_bed"
    elif "brain_cells" in detected_subjects:
        required_visual = "brain_cells_cluster"
    elif "neurons" in detected_subjects:
        required_visual = "neurons_network"
    elif "brain_activity" in detected_subjects:
        required_visual = "anatomical_brain_activity"
    elif "brain" in detected_subjects:
        required_visual = "character_presenting_anatomical_brain" if has_character else "anatomical_brain"
    elif main_subject == "airplane" or "airplane" in objects:
        required_visual = "airplane_on_runway" if location == "runway_airport" else "airplane_in_sky"
    elif main_subject == "car" or "car" in objects:
        if location == "garage":
            required_visual = "car_parked_in_garage"
        elif location == "highway":
            required_visual = "car_driving_on_highway"
        elif location == "car_interior":
            required_visual = "car_interior_driving"
        else:
            required_visual = "car_on_street"
    elif main_subject == "submarine":
        required_visual = "submarine_underwater"
    else:
        required_visual = f"{main_subject}_{action}"

    return {
        "narration": sentence,
        "main_subject": main_subject,
        "secondary_subjects": secondary_subjects,
        "action": action,
        "objects": objects,
        "location": location,
        "time_of_day": time_of_day,
        "emotional_context": emotional_context,
        "physical_state_and_pose": pose,
        "has_character": has_character,
        "required_visual_subject": required_visual,
        "visual_scale": visual_scale,
    }


def analyze_script_semantics(sentences: list[str], topic: str = "", style_mode: str = "zack_d_films") -> list[dict[str, Any]]:
    """Analyze a full multi-sentence script while carrying forward conversational context."""
    results: list[dict[str, Any]] = []
    prev: dict[str, Any] | None = None
    for idx, sent in enumerate(sentences, start=1):
        sem = analyze_sentence_semantics(sent, topic=topic, style_mode=style_mode, prev_context=prev)
        sem["scene_number"] = idx
        results.append(sem)
        prev = sem
    return results
