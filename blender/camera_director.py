"""Blender Cinematic Camera Director (Module 5 Execution).

Applies structured camera shot sequences (`establishing_wide`, `medium`,
`closeup`, `macro`, `tracking`, `orbit`, `smooth_zoom`, `over_the_shoulder`)
with Bezier interpolation and TrackTo target constraints.
"""
from __future__ import annotations

import math
from typing import Any

import bpy


def setup_directed_camera(
    spec: dict[str, Any],
    env_name: str,
    focus_loc: tuple[float, float, float],
    res_x: int = 1080,
    res_y: int = 1920,
) -> bpy.types.Object:
    """Create vertical 9:16 camera and focus target guided by camera_direction plan."""
    cam_dir = spec.get("camera_direction", {}) or {}
    shots = cam_dir.get("shot_sequence", [])

    # Initial framing from shot 0 if present, otherwise environment defaults
    if shots:
        first = shots[0]
        cam_loc = tuple(float(v) for v in first.get("location", [0.45, -2.75, 1.45]))
        target_loc = tuple(float(v) for v in first.get("target", focus_loc))
        focal_mm = float(first.get("focal_mm", 32.0))
    else:
        cam_loc = (0.45, -2.75, 1.45)
        target_loc = focus_loc
        focal_mm = 32.0

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target_loc)
    target = bpy.context.active_object
    target.name = "CameraTarget"

    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    cam.name = "MainCamera"
    cam.data.lens = focal_mm
    cam.data.sensor_width = 36.0
    cam.data.clip_end = 250.0
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = 4.0

    track = cam.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    return cam


def animate_directed_camera(
    spec: dict[str, Any],
    frame_start: int,
    frame_end: int,
) -> None:
    """Animate camera and target across planned shot sequence with smooth easing."""
    cam = bpy.data.objects.get("MainCamera")
    target = bpy.data.objects.get("CameraTarget") or bpy.data.objects.get("CameraFocusTarget")
    if not cam or not target:
        return

    cam_dir = spec.get("camera_direction", {}) or {}
    shots = cam_dir.get("shot_sequence", [])
    movement = str(cam_dir.get("camera_movement", "smooth_zoom") or "smooth_zoom")
    span = max(1, frame_end - frame_start)

    if len(shots) >= 2:
        for shot in shots:
            p0, p1 = shot.get("progress_range", [0.0, 1.0])
            f0 = frame_start + int(round(float(p0) * span))
            f1 = frame_start + int(round(float(p1) * span))
            loc = tuple(float(v) for v in shot.get("location", cam.location))
            tgt = tuple(float(v) for v in shot.get("target", target.location))
            lens = float(shot.get("focal_mm", cam.data.lens))

            cam.location = loc
            cam.keyframe_insert(data_path="location", frame=f0)
            target.location = tgt
            target.keyframe_insert(data_path="location", frame=f0)
            cam.data.lens = lens
            cam.data.keyframe_insert(data_path="lens", frame=f0)

            # Subtle drift or tracking motion within final shot
            if f1 >= frame_end:
                end_loc = list(loc)
                end_tgt = list(tgt)
                if movement == "tracking":
                    # Pace beside moving airplane/car along +Y
                    delta_y = 0.55 if spec.get("environment") == "outdoor_sky" else 2.2
                    end_loc[1] += delta_y
                    end_tgt[1] += delta_y
                elif movement == "orbit":
                    end_loc[0] -= 0.65
                elif movement == "smooth_zoom":
                    lens += 4.0
                cam.location = tuple(end_loc)
                cam.keyframe_insert(data_path="location", frame=frame_end)
                target.location = tuple(end_tgt)
                target.keyframe_insert(data_path="location", frame=frame_end)
                cam.data.lens = lens
                cam.data.keyframe_insert(data_path="lens", frame=frame_end)
    elif len(shots) == 1:
        s = shots[0]
        loc = list(float(v) for v in s.get("location", cam.location))
        tgt = list(float(v) for v in s.get("target", target.location))
        lens = float(s.get("focal_mm", cam.data.lens))
        cam.location = tuple(loc)
        cam.keyframe_insert(data_path="location", frame=frame_start)
        target.location = tuple(tgt)
        target.keyframe_insert(data_path="location", frame=frame_start)
        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=frame_start)

        end_loc = list(loc)
        end_tgt = list(tgt)
        if movement == "tracking":
            end_loc[1] += 2.4
            end_tgt[1] += 2.4
        elif movement == "orbit":
            end_loc[0] -= 0.75
            end_loc[1] += 0.35
        else:
            lens += 5.0

        cam.location = tuple(end_loc)
        cam.keyframe_insert(data_path="location", frame=frame_end)
        target.location = tuple(end_tgt)
        target.keyframe_insert(data_path="location", frame=frame_end)
        cam.data.lens = lens
        cam.data.keyframe_insert(data_path="lens", frame=frame_end)

    # Smooth Bezier easing on all camera & target F-curves
    for anim_obj in (cam, target, cam.data):
        if anim_obj.animation_data and anim_obj.animation_data.action:
            for fcurve in anim_obj.animation_data.action.fcurves:
                for kp in fcurve.keyframe_points:
                    kp.interpolation = "BEZIER"
