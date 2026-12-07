"""Context-Aware Environment Selector.

Maps semantic sentence fields + visual subject info into concrete 3D
environments and time-appropriate lighting presets instead of falling back
to a generic default room.
"""
from __future__ import annotations

import re
from typing import Any


def _has_any(text: str, terms: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(t)}\b", text) for t in terms)


ENVIRONMENT_PROFILES: dict[str, dict[str, Any]] = {
    "bedroom": {
        "blender_env": "bedroom",
        "lighting": "night_warm_lamp",
        "time_of_day": "night",
        "required_env_objects": ["bed_frame", "mattress", "pillow", "blanket", "nightstand", "lamp", "window"],
        "mood": "calm_sleep",
        "description": "Cozy bedroom with bed, mattress, pillow, blanket, nightstand, warm lamp, and night window.",
    },
    "outdoor_sky": {
        "blender_env": "outdoor_sky",
        "lighting": "daylight_sun_sky",
        "time_of_day": "day",
        "required_env_objects": ["sky_dome", "clouds", "distant_horizon"],
        "mood": "open_aerial",
        "description": "Outdoor atmospheric sky with volumetric cloud clusters and bright directional sunlight.",
    },
    "runway_airport": {
        "blender_env": "runway_airport",
        "lighting": "daylight_sun_sky",
        "time_of_day": "day",
        "required_env_objects": ["runway_tarmac", "runway_markings", "sky_dome", "clouds"],
        "mood": "aviation_ground",
        "description": "Airport runway tarmac with painted centerline markings under open sky.",
    },
    "garage": {
        "blender_env": "garage",
        "lighting": "garage_overhead_industrial",
        "time_of_day": "indoor",
        "required_env_objects": ["garage_floor", "garage_walls", "garage_door", "workbench", "overhead_light"],
        "mood": "enclosed_workshop",
        "description": "Enclosed residential/workshop garage bay with roll-up door, concrete floor, and workbench.",
    },
    "highway": {
        "blender_env": "highway",
        "lighting": "daylight_sun_sky",
        "time_of_day": "day",
        "required_env_objects": ["asphalt_road", "lane_markings", "guardrails", "street_lights", "sky_dome"],
        "mood": "high_speed_motion",
        "description": "Multi-lane highway with asphalt pavement, yellow/white markings, guardrails, and light poles.",
    },
    "city_street": {
        "blender_env": "city_street",
        "lighting": "urban_daylight",
        "time_of_day": "day",
        "required_env_objects": ["asphalt_road", "sidewalk", "city_buildings", "street_lights"],
        "mood": "urban_transit",
        "description": "Urban city street flanked by sidewalks, building silhouettes, and street lights.",
    },
    "car_interior": {
        "blender_env": "car_interior",
        "lighting": "dashboard_ambient",
        "time_of_day": "day",
        "required_env_objects": ["dashboard", "steering_wheel", "windshield", "driver_seat"],
        "mood": "cockpit_driver",
        "description": "Vehicle cabin interior with dashboard, steering wheel, seats, and windshield view.",
    },
    "space_cosmos": {
        "blender_env": "space_cosmos",
        "lighting": "deep_space_rim",
        "time_of_day": "space",
        "required_env_objects": ["starfield", "planet", "nebula_backdrop"],
        "mood": "cosmic_vastness",
        "description": "Deep space environment with stars, illuminated planet sphere, and crisp solar rim light.",
    },
    "ocean_underwater": {
        "blender_env": "ocean_underwater",
        "lighting": "underwater_caustic_blue",
        "time_of_day": "underwater",
        "required_env_objects": ["water_volume", "caustic_light_rays", "seafloor", "bubbles"],
        "mood": "deep_submerged",
        "description": "Submerged ocean depth environment with blue water scattering, seabed, and suspended particles.",
    },
    "ocean_surface": {
        "blender_env": "ocean_surface",
        "lighting": "maritime_sunlight",
        "time_of_day": "day",
        "required_env_objects": ["ocean_waves", "sky_dome", "horizon"],
        "mood": "open_sea",
        "description": "Open ocean water surface with sculpted waves under open sky.",
    },
    "anatomical_brain": {
        "blender_env": "anatomical_brain",
        "lighting": "clinical_dramatic_key",
        "time_of_day": "studio",
        "required_env_objects": ["presentation_pedestal", "medical_backdrop"],
        "mood": "educational_clarity",
        "description": "Clean scientific/educational presentation stage tailored for clear 3D brain visualization.",
    },
    "microscopic_neural": {
        "blender_env": "microscopic_neural",
        "lighting": "bioluminescent_micro",
        "time_of_day": "microscopic",
        "required_env_objects": ["neural_depth_particles", "synaptic_backdrop"],
        "mood": "microscopic_science",
        "description": "Dark teal microscopic environment isolating neurons, synapses, or cellular structures.",
    },
    "anatomical_interior": {
        "blender_env": "anatomical_interior",
        "lighting": "clinical_dramatic_key",
        "time_of_day": "studio",
        "required_env_objects": ["anatomical_backdrop"],
        "mood": "educational_clarity",
        "description": "Scientific studio space for anatomical visualizations.",
    },
    "airplane_cabin": {
        "blender_env": "airplane_cabin",
        "lighting": "cabin_cool_day",
        "time_of_day": "day",
        "required_env_objects": ["cabin_seats", "cabin_windows", "overhead_bins"],
        "mood": "tense_cabin",
        "description": "Commercial aircraft passenger cabin interior.",
    },
    "modern_room": {
        "blender_env": "modern_room",
        "lighting": "warm_studio_interior",
        "time_of_day": "day",
        "required_env_objects": ["floor", "walls", "desk"],
        "mood": "neutral_indoor",
        "description": "Clean contemporary room for general dialogue, work, or indoor storytelling.",
    },
    "historical_courtyard": {
        "blender_env": "historical_courtyard",
        "lighting": "golden_courtyard_sun",
        "time_of_day": "day",
        "required_env_objects": ["stone_tiles", "arch_columns"],
        "mood": "historical",
        "description": "Historical stone courtyard.",
    },
}


def select_environment(
    semantic: dict[str, Any],
    subject_info: dict[str, Any],
    prev_env: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Choose the best-fitting 3D environment profile from semantic meaning."""
    sentence_low = (semantic.get("narration") or semantic.get("sentence") or "").lower()
    location = str(semantic.get("location", "") or "").lower().strip()
    action = str(semantic.get("action", "") or "").lower().strip()
    time_of_day = str(semantic.get("time_of_day", "day") or "day").lower().strip()
    subject_key = str(subject_info.get("subject_key", "") or "").lower()
    scale = str(subject_info.get("visual_scale", "full_environment") or "full_environment").lower()

    env_key = ""

    # 1. Microscopic vs Anatomical brain distinction
    if subject_key in ("neurons", "brain_cells") or scale == "microscopic":
        env_key = "microscopic_neural"
    elif subject_key in ("human_brain", "brain_activity"):
        # If discussing the brain with a speaker/character in context, use anatomical_brain stage
        env_key = "anatomical_brain"

    # 2. Sleeping / Bedroom context
    elif location in ("bedroom", "bed") or action in ("sleeping", "lying_on_bed") or _has_any(
        sentence_low, ("bedroom", "falls asleep", "fall asleep", "asleep", "sleeping", "on a bed", "on the bed", "mattress", "pillow")
    ):
        env_key = "bedroom"

    # 3. Airplane / Aviation / Cabin context
    elif (
        subject_key == "airplane"
        or location in ("airplane_cabin", "cabin", "sky", "airport", "runway")
        or _has_any(sentence_low, ("airplane", "aeroplane", "aircraft", "plane", "jet", "cabin", "passenger", "cockpit", "bleed hole", "outer pane", "middle pane"))
    ):
        if _has_any(sentence_low, ("cabin", "passenger", "aisle", "cockpit interior", "bleed hole", "middle pane", "outer pane")):
            env_key = "airplane_cabin"
        elif _has_any(sentence_low, ("runway", "tarmac", "airport", "parked", "landed", "gate")):
            env_key = "runway_airport"
        else:
            env_key = "outdoor_sky"

    # 4. Car / Vehicle context (garage vs highway vs city vs interior)
    elif subject_key == "car" or _has_any(sentence_low, ("car", "vehicle", "sedan", "suv", "truck")):
        if _has_any(sentence_low, ("garage", "workshop", "carport")):
            env_key = "garage"
        elif _has_any(sentence_low, ("inside the car", "inside a car", "steering wheel", "dashboard", "car interior")):
            env_key = "car_interior"
        elif _has_any(sentence_low, ("city", "downtown", "street", "urban", "intersection", "traffic")):
            env_key = "city_street"
        elif _has_any(sentence_low, ("highway", "freeway", "motorway", "expressway", "driving", "road")):
            env_key = "highway"
        elif action == "parked" or location == "garage":
            env_key = "garage"
        else:
            env_key = "highway"

    # 5. Space context
    elif location in ("space", "orbit", "cosmos", "space_cosmos") or subject_key == "spacecraft" or _has_any(
        sentence_low, ("space", "planet", "orbit", "astronaut", "galaxy", "moon", "mars", "spacecraft", "rocket")
    ):
        env_key = "space_cosmos"

    # 6. Ocean / Submarine context (word boundaries prevent "sea" matching "sealed")
    elif subject_key == "submarine" or location in ("ocean", "sea", "underwater", "ocean_underwater", "ocean_surface") or _has_any(
        sentence_low, ("underwater", "submerged", "deep sea", "ocean floor", "submarine", "ocean", "sea", "waves")
    ):
        if _has_any(sentence_low, ("surface", "waves", "boat", "ship", "floating on")):
            env_key = "ocean_surface"
        else:
            env_key = "ocean_underwater"

    # 7. Fallback to explicit semantic location or continuity
    if not env_key:
        location_map = {
            "bedroom": "bedroom",
            "sky": "outdoor_sky",
            "outdoor_sky": "outdoor_sky",
            "airport": "runway_airport",
            "runway_airport": "runway_airport",
            "garage": "garage",
            "highway": "highway",
            "city_street": "city_street",
            "car_interior": "car_interior",
            "space": "space_cosmos",
            "space_cosmos": "space_cosmos",
            "ocean": "ocean_underwater",
            "ocean_underwater": "ocean_underwater",
            "ocean_surface": "ocean_surface",
            "cabin": "airplane_cabin",
            "airplane_cabin": "airplane_cabin",
            "anatomical_brain": "anatomical_brain",
            "microscopic_neural": "microscopic_neural",
            "laboratory": "anatomical_brain",
            "room": "modern_room",
            "courtyard": "historical_courtyard",
        }
        if location in location_map:
            env_key = location_map[location]
        elif prev_env and location in ("", "unknown", "same"):
            env_key = prev_env.get("environment_key", "modern_room")
        else:
            env_key = "modern_room"

    profile = dict(ENVIRONMENT_PROFILES.get(env_key, ENVIRONMENT_PROFILES["modern_room"]))

    # Override lighting if nighttime / dark explicitly mentioned
    lighting = profile["lighting"]
    if time_of_day == "night" and env_key in ("outdoor_sky", "highway", "city_street"):
        lighting = "night_moonlight"
    elif time_of_day == "night" and env_key == "bedroom":
        lighting = "night_warm_lamp"

    return {
        "environment_key": env_key,
        "blender_env": profile["blender_env"],
        "lighting": lighting,
        "time_of_day": time_of_day if time_of_day != "unknown" else profile["time_of_day"],
        "required_env_objects": list(profile["required_env_objects"]),
        "mood": profile["mood"],
        "description": profile["description"],
    }
