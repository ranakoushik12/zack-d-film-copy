"""Context-Aware Pose & Subject Motion Animation for Blender 4.2.3 LTS."""
from __future__ import annotations

import math
from typing import Any, Callable

import bpy


def animate_context_pose_and_subjects(
    rig: bpy.types.Object | None,
    spec: dict[str, Any],
    f0: int,
    f_mid: int,
    f1: int,
    key_pose_bone: Callable[..., None],
    key_facial_shape: Callable[..., None],
    apply_blink: Callable[[int, int], None],
) -> bool:
    """Animate semantic character poses and context subjects (Car, SkyAirplane, Brain).

    Returns True if a context-specific pose/animation handled the rig/scene.
    """
    pose_details = spec.get("pose_details", {}) or {}
    pose_key = str(spec.get("character_pose", "") or pose_details.get("pose_key", "") or "").lower()
    env_name = str(spec.get("environment", "") or "").lower()
    eyes_closed = bool(pose_details.get("eyes_closed", False))

    # 1. Animate Context Subjects (Flying Airplane, Driving Car, Glowing Brain)
    plane = bpy.data.objects.get("SkyAirplane")
    if plane and env_name == "outdoor_sky":
        base_loc = tuple(plane.location)
        plane.location = (base_loc[0], base_loc[1] - 0.25, base_loc[2] - 0.08)
        plane.rotation_euler = (math.radians(4.0), math.radians(-10.0), math.radians(2.0))
        plane.keyframe_insert(data_path="location", frame=f0)
        plane.keyframe_insert(data_path="rotation_euler", frame=f0)

        plane.location = (base_loc[0], base_loc[1] + 0.55, base_loc[2] + 0.08)
        plane.rotation_euler = (math.radians(5.0), math.radians(-6.0), math.radians(0.0))
        plane.keyframe_insert(data_path="location", frame=f1)
        plane.keyframe_insert(data_path="rotation_euler", frame=f1)

    car = bpy.data.objects.get("CarMain")
    if car and env_name in ("highway", "city_street"):
        base_loc = tuple(car.location)
        car.location = (base_loc[0], base_loc[1] - 0.8, 0.0)
        car.keyframe_insert(data_path="location", frame=f0)
        car.location = (base_loc[0], base_loc[1] + 2.8, 0.0)
        car.keyframe_insert(data_path="location", frame=f1)

        # Rotate all 4 WheelAxle empties cleanly around world X with zero gimbal tumble
        for wtag in ("FL", "FR", "RL", "RR"):
            axle = bpy.data.objects.get(f"WheelAxle_{wtag}")
            if axle:
                axle.rotation_euler = (0.0, 0.0, 0.0)
                axle.keyframe_insert(data_path="rotation_euler", frame=f0)
                axle.rotation_euler = (math.radians(-540.0), 0.0, 0.0)
                axle.keyframe_insert(data_path="rotation_euler", frame=f1)

    brain = bpy.data.objects.get("HumanBrain")
    if brain:
        base_loc = tuple(brain.location)
        brain.rotation_euler = (0.0, 0.0, math.radians(-12.0))
        brain.keyframe_insert(data_path="rotation_euler", frame=f0)
        brain.rotation_euler = (0.0, 0.0, math.radians(18.0))
        brain.keyframe_insert(data_path="rotation_euler", frame=f1)

    # 2. Animate Rigged Character by Semantic Pose
    if not rig:
        return True

    if pose_key in ("sleeping_back", "sleeping_side", "lying_back"):
        # Relaxed arms resting softly by body, gentle breathing in chest, eyes closed if asleep
        key_pose_bone(rig, "Head", f0, (4.0, 0.0, 6.0))
        key_pose_bone(rig, "Head", f1, (6.0, 0.0, -4.0))
        key_pose_bone(rig, "Chest", f0, (0.0, 0.0, 0.0))
        key_pose_bone(rig, "Chest", f_mid, (-3.0, 0.0, 0.0))
        key_pose_bone(rig, "Chest", f1, (0.0, 0.0, 0.0))
        key_pose_bone(rig, "UpperArm_L", f0, (4.0, 0.0, 14.0))
        key_pose_bone(rig, "UpperArm_R", f0, (4.0, 0.0, -14.0))
        key_pose_bone(rig, "Forearm_L", f0, (-12.0, 0.0, 0.0))
        key_pose_bone(rig, "Forearm_R", f0, (-12.0, 0.0, 0.0))
        if eyes_closed:
            key_facial_shape("HeroUpperLid", "blink", f0, 1.0)
            key_facial_shape("HeroUpperLid", "blink", f_mid, 1.0)
            key_facial_shape("HeroUpperLid", "blink", f1, 1.0)
            # Ensure eyeballs/irises never poke through closed eyelids during sleep
            for obj in bpy.data.objects:
                if obj.name.startswith(("HeroEyeSclera", "HeroEyeIris", "HeroEyePupil")):
                    obj.hide_render = True
                    obj.hide_viewport = True
                elif obj.name.startswith("HeroUpperLid"):
                    obj.location.y -= 0.004
                    obj.location.z -= 0.008
        return True

    if pose_key == "pointing":
        # Presenter stands beside HumanBrain (+X) gesturing gently toward it with right arm
        key_pose_bone(rig, "Head", f0, (0.0, 0.0, 12.0))
        key_pose_bone(rig, "Head", f_mid, (-2.0, 0.0, 16.0))
        key_pose_bone(rig, "Head", f1, (0.0, 0.0, 6.0))
        key_pose_bone(rig, "Spine", f0, (0.0, 0.0, 8.0))
        key_pose_bone(rig, "Spine", f1, (2.0, 0.0, 12.0))

        # Left arm raised gracefully across/toward +X subject
        key_pose_bone(rig, "UpperArm_L", f0, (-42.0, 0.0, -18.0))
        key_pose_bone(rig, "UpperArm_L", f_mid, (-68.0, 0.0, -24.0))
        key_pose_bone(rig, "UpperArm_L", f1, (-58.0, 0.0, -20.0))
        key_pose_bone(rig, "Forearm_L", f0, (-48.0, 0.0, 0.0))
        key_pose_bone(rig, "Forearm_L", f_mid, (-25.0, 0.0, 0.0))
        key_pose_bone(rig, "Forearm_L", f1, (-32.0, 0.0, 0.0))

        key_pose_bone(rig, "UpperArm_R", f0, (-14.0, 0.0, -12.0))
        key_pose_bone(rig, "Forearm_R", f0, (-38.0, 0.0, 0.0))

        key_facial_shape("HeroHead", "smile", f0, 0.35)
        key_facial_shape("HeroHead", "jaw_open", f_mid, 0.45)
        key_facial_shape("HeroHead", "jaw_open", f1, 0.12)
        apply_blink(f0, f1)
        return True

    if pose_key == "sitting" and env_name == "airplane_cabin":
        for f in (f0, f1):
            key_pose_bone(rig, "Thigh_L", f, (-86.0, 0.0, 4.0))
            key_pose_bone(rig, "Thigh_R", f, (-86.0, 0.0, -4.0))
            key_pose_bone(rig, "Shin_L", f, (86.0, 0.0, 0.0))
            key_pose_bone(rig, "Shin_R", f, (86.0, 0.0, 0.0))
        key_pose_bone(rig, "Head", f0, (0.0, 0.0, -18.0))
        key_pose_bone(rig, "Head", f1, (-4.0, 0.0, -28.0))
        key_pose_bone(rig, "UpperArm_R", f0, (-45.0, 0.0, -22.0))
        key_pose_bone(rig, "Forearm_R", f0, (-35.0, 0.0, 0.0))
        key_pose_bone(rig, "UpperArm_L", f0, (-20.0, 0.0, 10.0))
        key_facial_shape("HeroHead", "smile", f0, 0.25)
        key_facial_shape("HeroHead", "jaw_open", f_mid, 0.35)
        apply_blink(f0, f1)
        return True

    if pose_key == "driving":
        for f in (f0, f1):
            key_pose_bone(rig, "Thigh_L", f, (-86.0, 0.0, 4.0))
            key_pose_bone(rig, "Thigh_R", f, (-86.0, 0.0, -4.0))
            key_pose_bone(rig, "Shin_L", f, (86.0, 0.0, 0.0))
            key_pose_bone(rig, "Shin_R", f, (86.0, 0.0, 0.0))
            key_pose_bone(rig, "UpperArm_L", f, (-60.0, 0.0, 8.0))
            key_pose_bone(rig, "UpperArm_R", f, (-60.0, 0.0, -8.0))
            key_pose_bone(rig, "Forearm_L", f, (-42.0, 0.0, 0.0))
            key_pose_bone(rig, "Forearm_R", f, (-42.0, 0.0, 0.0))
        apply_blink(f0, f1)
        return True

    return False
