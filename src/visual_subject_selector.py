"""Visual Subject Selector & Scale Hierarchy Planner.

Distinguishes between related anatomical/scientific/object visual subjects
so the pipeline never substitutes a microscopic object when a macro or
anatomical subject is requested, and inserts progressive bridging shots
before entering microscopic scales.
"""
from __future__ import annotations

from typing import Any


SUBJECT_CATALOG: dict[str, dict[str, Any]] = {
    "human_brain": {
        "visual_scale": "anatomical",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_brain_prop",
        "model_aliases": ["brain.glb", "human_brain.glb", "brain.obj"],
        "requires_character_context": True,
        "activity_mode": "none",
        "description": "Anatomically recognizable 3D human brain with folded hemispheres, cerebellum, and brainstem.",
    },
    "brain_activity": {
        "visual_scale": "anatomical",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_brain_prop",
        "model_aliases": ["brain_activity.glb", "brain.glb"],
        "requires_character_context": True,
        "activity_mode": "synaptic_pulses",
        "description": "Anatomical 3D human brain with glowing electrical neural activity pathways.",
    },
    "neurons": {
        "visual_scale": "microscopic",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_neuron_prop",
        "model_aliases": ["neuron.glb", "neurons.glb"],
        "parent_bridge_subject": "human_brain",
        "activity_mode": "action_potential",
        "description": "3D neuron cluster with soma, branching dendrites, axon, and traveling electrical impulse.",
    },
    "brain_cells": {
        "visual_scale": "microscopic",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_brain_cells_prop",
        "model_aliases": ["brain_cells.glb", "glia.glb"],
        "parent_bridge_subject": "human_brain",
        "activity_mode": "cellular",
        "description": "Cellular neural/glial clusters with cell membranes, nuclei, and interconnecting processes.",
    },
    "airplane": {
        "visual_scale": "full_environment",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_aircraft_prop",
        "model_aliases": ["airplane.glb", "aircraft.glb", "plane.obj"],
        "description": "Commercial jet aircraft with fuselage, swept wings, tailfin, and twin engines.",
    },
    "car": {
        "visual_scale": "full_environment",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_car_prop",
        "model_aliases": ["car.glb", "sedan.glb", "car.obj"],
        "description": "3D passenger car with sculpted chassis, glass cabin, four rotating wheels, and headlights.",
    },
    "submarine": {
        "visual_scale": "full_environment",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_submarine_prop",
        "model_aliases": ["submarine.glb"],
        "description": "Underwater submarine with hull, conning tower, periscope, and rear propeller.",
    },
    "bed_setup": {
        "visual_scale": "full_environment",
        "asset_type": "environment_prop",
        "procedural_builder": "build_bedroom_bed",
        "model_aliases": ["bed.glb"],
        "description": "Bedroom bed frame, mattress, pillow, and blanket.",
    },
    "computer_setup": {
        "visual_scale": "object_level",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_computer_prop",
        "model_aliases": ["computer.glb", "laptop.glb"],
        "description": "Desktop computer monitor, keyboard, and desk setup.",
    },
    "mouse": {
        "visual_scale": "object_level",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_mouse_prop",
        "model_aliases": ["mouse.glb"],
        "description": "Computer mouse positioned alongside a workstation.",
    },
    "spacecraft": {
        "visual_scale": "full_environment",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_chamber_prop",
        "model_aliases": ["spacecraft.glb", "rocket.glb"],
        "description": "Spacecraft / deep-space module.",
    },
    "pressure_valve": {
        "visual_scale": "object_level",
        "asset_type": "procedural_mesh",
        "procedural_builder": "build_valve_prop",
        "model_aliases": ["valve.glb"],
        "description": "Mechanical pressure control valve.",
    },
    "human_character": {
        "visual_scale": "full_environment",
        "asset_type": "rigged_character",
        "procedural_builder": "HeroRig",
        "model_aliases": ["hero_character.blend"],
        "description": "Rigged 3D human character with facial expressions and skeletal animation.",
    },
}


def select_visual_subject(
    semantic: dict[str, Any],
    prev_subject: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Select the exact visual subject and validate scale transitions.

    Ensures strict separation between:
    - brain -> anatomical brain (`human_brain`)
    - brain activity -> anatomical brain with signal glow (`brain_activity`)
    - neurons -> microscopic neuron (`neurons`)
    - brain cells -> microscopic cellular cluster (`brain_cells`)
    And prevents an abrupt unlinked jump from macro/environment into microscopic.
    """
    sentence_low = (semantic.get("narration") or semantic.get("sentence") or "").lower()
    req = str(semantic.get("required_visual_subject", "") or "").lower().strip()
    main_subj = str(semantic.get("main_subject", "") or "").lower().strip()
    scale = str(semantic.get("visual_scale", "full_environment") or "full_environment").lower()

    # Exact semantic distinction for brain-related terminology
    if any(k in sentence_low for k in ("neuron", "neurons", "axon", "dendrite", "synapse", "synapses")) or req == "neurons" or main_subj == "neurons":
        subject_key = "neurons"
    elif any(k in sentence_low for k in ("brain cell", "brain cells", "glial", "astrocyte", "microglia")) or req == "brain_cells" or main_subj == "brain_cells":
        subject_key = "brain_cells"
    elif "brain activity" in sentence_low or req == "brain_activity" or (
        ("brain" in sentence_low or main_subj == "brain") and any(k in sentence_low for k in ("activity", "signals", "waves", "firing", "scan", "lighting up", "spreads"))
    ):
        subject_key = "brain_activity"
    elif "brain" in sentence_low or main_subj in ("brain", "human_brain") or req in ("human_brain", "anatomical_brain", "character_presenting_anatomical_brain"):
        subject_key = "human_brain"
    elif req in SUBJECT_CATALOG:
        subject_key = req
    elif main_subj in SUBJECT_CATALOG:
        subject_key = main_subj
    elif any(obj in SUBJECT_CATALOG for obj in semantic.get("objects", [])):
        subject_key = next(obj for obj in semantic.get("objects", []) if obj in SUBJECT_CATALOG)
    elif semantic.get("has_character", True):
        subject_key = "human_character"
    else:
        subject_key = req or main_subj or "human_character"

    catalog_entry = SUBJECT_CATALOG.get(
        subject_key,
        {
            "visual_scale": scale,
            "asset_type": "procedural_mesh",
            "procedural_builder": "spawn_generic_prop",
            "model_aliases": [],
            "description": f"3D visual representation for {subject_key}",
        },
    )

    resolved_scale = catalog_entry.get("visual_scale", scale)

    # Check progressive transition logic before microscopic zoom
    prev_scale = (prev_subject or {}).get("visual_scale", "full_environment")
    prev_key = (prev_subject or {}).get("subject_key", "")
    needs_progressive_bridge = False
    bridge_sequence: list[str] = []

    if resolved_scale == "microscopic" and prev_scale not in ("microscopic", "anatomical"):
        needs_progressive_bridge = True
        parent = catalog_entry.get("parent_bridge_subject", "human_brain")
        bridge_sequence = ["human_character", "head_closeup", parent, subject_key]
    elif subject_key in ("human_brain", "brain_activity"):
        if semantic.get("has_character", True):
            bridge_sequence = ["human_character", "head_closeup", subject_key]
        else:
            bridge_sequence = [subject_key]
    elif prev_key == subject_key:
        bridge_sequence = [subject_key]
    else:
        bridge_sequence = [subject_key]

    return {
        "subject_key": subject_key,
        "visual_scale": resolved_scale,
        "asset_type": catalog_entry.get("asset_type", "procedural_mesh"),
        "procedural_builder": catalog_entry.get("procedural_builder", "HeroRig"),
        "model_aliases": list(catalog_entry.get("model_aliases", [])),
        "activity_mode": catalog_entry.get("activity_mode", "none"),
        "requires_character_context": bool(
            catalog_entry.get("requires_character_context", False)
            or semantic.get("has_character", False)
        ),
        "needs_progressive_bridge": needs_progressive_bridge,
        "progressive_hierarchy": bridge_sequence,
        "description": catalog_entry.get("description", ""),
    }
