"""Rebuilt Blender 4.2+ 3D scene builder, skeletal/facial animator, and Cycles GPU/CPU renderer.

Replaces primitive mannequins with reusable rigged hero_character.blend + detailed
story-matched environments, Depth of Field, Compositor glare, and Cycles GPU/CPU support.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector

# Ensure blender/ directory is importable when invoked via `blender -b -P blender/scene_builder.py`
BLENDER_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BLENDER_DIR.parent
if str(BLENDER_DIR) not in sys.path:
    sys.path.insert(0, str(BLENDER_DIR))

from animate_context import animate_context_pose_and_subjects  # noqa: E402
from camera_director import animate_directed_camera, setup_directed_camera  # noqa: E402
from environments import ENV_BUILDERS  # noqa: E402
from object_builders import spawn_manifest_objects  # noqa: E402
from object_builders_context import spawn_context_subjects  # noqa: E402

ASSETS_MODELS_DIR = PROJECT_ROOT / "assets" / "models"

HERO_CHAR_BLEND = PROJECT_ROOT / "assets" / "characters" / "hero_character.blend"


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []

    parser = argparse.ArgumentParser(description="Blender 3D Video Factory Builder (Rebuilt)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build")
    p_build.add_argument("--spec", required=True)
    p_build.add_argument("--out", required=True)

    p_anim = sub.add_parser("animate")
    p_anim.add_argument("--spec", required=True)
    p_anim.add_argument("--out", required=True)

    p_ren = sub.add_parser("render")
    p_ren.add_argument("--frames-dir", required=True)
    p_ren.add_argument("--quality", default="high")
    p_ren.add_argument("--engine", default="CYCLES")
    p_ren.add_argument("--width", type=int, default=1080)
    p_ren.add_argument("--height", type=int, default=1920)
    p_ren.add_argument("--fps", type=int, default=30)
    p_ren.add_argument("--samples", type=int, default=48)
    p_ren.add_argument("--compositor", action="store_true")
    p_ren.add_argument("--single-frame", type=int, default=0, help="Render only this frame index for fast look-dev inspection")
    p_ren.add_argument("--resume", action="store_true", help="Skip already-rendered valid PNG frames cleanly")

    return parser.parse_args(argv)


def _ensure_hero_blend() -> Path:
    """Return cached hero_character.blend (built in a separate Blender process by generate_scenes.py)."""
    if HERO_CHAR_BLEND.exists() and HERO_CHAR_BLEND.stat().st_size > 100_000:
        return HERO_CHAR_BLEND
    raise FileNotFoundError(
        f"Missing {HERO_CHAR_BLEND}. Build it via: blender -b --factory-startup -P blender/character_rig.py -- {HERO_CHAR_BLEND}"
    )


def _append_hero_character(
    location: tuple[float, float, float],
    rotation_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object | None:
    """Append the rigged HeroRig and all character meshes from hero_character.blend."""
    hero_path = _ensure_hero_blend()
    with bpy.data.libraries.load(str(hero_path), link=False) as (data_from, data_to):
        data_to.objects = [name for name in data_from.objects if name == "HeroRig" or name.startswith("Hero")]

    rig: bpy.types.Object | None = None
    for obj in data_to.objects:
        if obj is not None:
            bpy.context.collection.objects.link(obj)
            if obj.name == "HeroRig":
                rig = obj

    if rig is not None:
        rig.location = location
        rig.rotation_euler = tuple(math.radians(a) for a in rotation_deg)
    return rig


def _setup_camera_and_dof(env_name: str, focus_loc: tuple[float, float, float]) -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=focus_loc)
    target = bpy.context.active_object
    target.name = "CameraTarget"

    cam_loc = (0.0, -2.5, 1.35) if env_name != "airplane_cabin" else (-0.45, -1.35, 1.25)
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    cam.name = "MainCamera"
    cam.data.lens = 38.0
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = 3.2

    track = cam.constraints.new(type="TRACK_TO")
    track.target = target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    bpy.context.scene.camera = cam
    return cam


def build_scene(spec: dict[str, Any], out_blend: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)

    env_name = spec.get("environment", "modern_room")
    env_builder = ENV_BUILDERS.get(env_name, ENV_BUILDERS["modern_room"])
    env_info = env_builder()

    pose_details = spec.get("pose_details", {}) or {}
    char_allowed = pose_details.get("character_present", env_info.get("hero_pose") != "none")
    if char_allowed and env_info.get("hero_pose") != "none":
        placement = pose_details.get("placement", {}) or {}
        hero_loc = tuple(placement.get("location", env_info.get("hero_loc", (0.0, 0.0, 0.0))))
        hero_rot = tuple(placement.get("rotation_deg", env_info.get("hero_rot_deg", (0.0, 0.0, 0.0))))
        _append_hero_character(
            (float(hero_loc[0]), float(hero_loc[1]), float(hero_loc[2])),
            (float(hero_rot[0]), float(hero_rot[1]), float(hero_rot[2])),
        )

    spawn_context_subjects(spec, models_dir=ASSETS_MODELS_DIR)
    if not spec.get("camera_direction"):
        spawn_manifest_objects(spec)

    # Hide cabin headphones unless the narration actually discusses headphones
    narration_low = str(spec.get("narration", "") or spec.get("narration_sentence", "") or "").lower()
    if env_name == "airplane_cabin" and "headphone" not in narration_low and spec.get("camera_direction"):
        for obj in bpy.data.objects:
            if obj.name == "InteractiveProp" or obj.name.startswith("PropHP_"):
                obj.hide_render = True
                obj.hide_viewport = True

    focus_loc = (0.05, 0.05, 1.18) if env_name == "airplane_cabin" else (0.0, 0.0, 1.25)
    if spec.get("camera_direction"):
        setup_directed_camera(spec, env_name, focus_loc)
    else:
        _setup_camera_and_dof(env_name, focus_loc)

    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


def _key_pose_bone(rig: bpy.types.Object, bone_name: str, frame: int, euler_deg: tuple[float, float, float], loc: tuple[float, float, float] | None = None) -> None:
    pb = rig.pose.bones.get(bone_name)
    if not pb:
        return
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = tuple(math.radians(a) for a in euler_deg)
    pb.keyframe_insert(data_path="rotation_euler", frame=frame)
    if loc is not None:
        pb.location = Vector(loc)
        pb.keyframe_insert(data_path="location", frame=frame)


def _key_facial_shape(obj_prefix: str, key_name: str, frame: int, value: float) -> None:
    for obj in bpy.data.objects:
        if obj.name.startswith(obj_prefix) and obj.data and getattr(obj.data, "shape_keys", None):
            kb = obj.data.shape_keys.key_blocks.get(key_name)
            if kb:
                kb.value = value
                kb.keyframe_insert(data_path="value", frame=frame)


def _apply_blink(frame_start: int, frame_end: int) -> None:
    mid = (frame_start + frame_end) // 2
    for bf in (min(frame_end - 3, frame_start + 14), mid):
        if bf <= frame_start + 1 or bf >= frame_end - 1:
            continue
        _key_facial_shape("HeroUpperLid", "blink", bf - 2, 0.0)
        _key_facial_shape("HeroUpperLid", "blink", bf, 1.0)
        _key_facial_shape("HeroUpperLid", "blink", bf + 3, 0.0)


def animate_scene(spec: dict[str, Any], out_blend: Path) -> None:
    scene = bpy.context.scene
    f0 = 1
    f1 = max(16, int(spec.get("frame_count", 75)))
    f_mid = max(2, f1 // 2)
    scene.frame_start = f0
    scene.frame_end = f1

    rig = bpy.data.objects.get("HeroRig")
    cam = bpy.data.objects.get("MainCamera")
    target = bpy.data.objects.get("CameraTarget")
    prop = bpy.data.objects.get("InteractiveProp")

    env_name = spec.get("environment", "modern_room")
    action = spec.get("character_action", "seated_cabin_reach")
    cam_move = spec.get("camera_movement", "establishing_push")

    # 1. Animate Rigged Character (Context-aware semantic pose OR legacy cabin actions)
    handled_context = animate_context_pose_and_subjects(
        rig,
        spec,
        f0,
        f_mid,
        f1,
        _key_pose_bone,
        _key_facial_shape,
        _apply_blink,
    )
    if rig and not handled_context:
        if env_name == "airplane_cabin":
            # Seated posture (hero_loc world Z=-0.44 already aligns Pelvis onto seat base!)
            for f in (f0, f_mid, f1):
                _key_pose_bone(rig, "Pelvis", f, (0.0, 0.0, 0.0))
                _key_pose_bone(rig, "Thigh_L", f, (-86.0, 0.0, 4.0))
                _key_pose_bone(rig, "Thigh_R", f, (-86.0, 0.0, -4.0))
                _key_pose_bone(rig, "Shin_L", f, (86.0, 0.0, 0.0))
                _key_pose_bone(rig, "Shin_R", f, (86.0, 0.0, 0.0))

            if action == "expression_ear_react":
                # Camera-facing hand lifts to ear/jaw as ears pop + surprised expression
                _key_pose_bone(rig, "Spine", f0, (4.0, 0.0, 0.0))
                _key_pose_bone(rig, "Spine", f1, (8.0, 0.0, -6.0))
                _key_pose_bone(rig, "Head", f0, (0.0, 0.0, 6.0))
                _key_pose_bone(rig, "Head", f_mid, (-8.0, 4.0, -10.0))
                _key_pose_bone(rig, "Head", f1, (-4.0, 2.0, -6.0))

                _key_pose_bone(rig, "UpperArm_L", f0, (-30.0, 0.0, 10.0))
                _key_pose_bone(rig, "UpperArm_L", f_mid, (-72.0, -10.0, 18.0))
                _key_pose_bone(rig, "UpperArm_L", f1, (-68.0, -8.0, 16.0))
                _key_pose_bone(rig, "Forearm_L", f0, (-48.0, 0.0, 0.0))
                _key_pose_bone(rig, "Forearm_L", f_mid, (-108.0, 10.0, -14.0))
                _key_pose_bone(rig, "Forearm_L", f1, (-100.0, 8.0, -12.0))
                for fn in ("Index_L", "Mid_L", "Ring_L", "Pinky_L"):
                    _key_pose_bone(rig, fn, f_mid, (-35.0, 0.0, 0.0))

                _key_facial_shape("HeroHead", "surprised", f0, 0.15)
                _key_facial_shape("HeroHead", "surprised", f_mid, 0.90)
                _key_facial_shape("HeroHead", "surprised", f1, 0.70)
                _key_facial_shape("HeroHead", "jaw_open", f_mid, 0.55)
                _key_facial_shape("HeroBrow", "brow_raise", f0, 0.1)
                _key_facial_shape("HeroBrow", "brow_raise", f_mid, 1.0)
            else:
                # Reaches both hands forward toward headphones on tray table and lifts them!
                _key_pose_bone(rig, "Spine", f0, (2.0, 0.0, 0.0))
                _key_pose_bone(rig, "Spine", f_mid, (12.0, 0.0, 0.0))
                _key_pose_bone(rig, "Spine", f1, (6.0, 0.0, 0.0))
                _key_pose_bone(rig, "Head", f0, (4.0, 0.0, 12.0))
                _key_pose_bone(rig, "Head", f_mid, (10.0, 0.0, 0.0))
                _key_pose_bone(rig, "Head", f1, (2.0, 0.0, -4.0))

                for side, sign in [("L", -1.0), ("R", 1.0)]:
                    _key_pose_bone(rig, f"UpperArm_{side}", f0, (-22.0, 0.0, sign * -8.0))
                    _key_pose_bone(rig, f"UpperArm_{side}", f_mid, (-58.0, 0.0, sign * 10.0))
                    _key_pose_bone(rig, f"UpperArm_{side}", f1, (-74.0, 0.0, sign * 6.0))
                    _key_pose_bone(rig, f"Forearm_{side}", f0, (-30.0, 0.0, 0.0))
                    _key_pose_bone(rig, f"Forearm_{side}", f_mid, (-42.0, 0.0, 0.0))
                    _key_pose_bone(rig, f"Forearm_{side}", f1, (-88.0, 0.0, 0.0))
                    for fn in (f"Index_{side}", f"Mid_{side}", f"Ring_{side}", f"Pinky_{side}"):
                        _key_pose_bone(rig, fn, f0, (0.0, 0.0, 0.0))
                        _key_pose_bone(rig, fn, f_mid, (-48.0, 0.0, 0.0))
                        _key_pose_bone(rig, fn, f1, (-55.0, 0.0, 0.0))

                _key_facial_shape("HeroHead", "smile", f0, 0.2)
                _key_facial_shape("HeroHead", "smile", f1, 0.5)
                _key_facial_shape("HeroBrow", "brow_raise", f_mid, 0.6)
        else:
            # Standing expressive explainer gesture + object inspection
            _key_pose_bone(rig, "Spine", f0, (0.0, 0.0, -4.0))
            _key_pose_bone(rig, "Spine", f1, (4.0, 0.0, 5.0))
            _key_pose_bone(rig, "Head", f0, (0.0, 0.0, -8.0))
            _key_pose_bone(rig, "Head", f1, (-4.0, 0.0, 8.0))
            _key_pose_bone(rig, "UpperArm_R", f0, (-18.0, 0.0, -10.0))
            _key_pose_bone(rig, "UpperArm_R", f_mid, (-55.0, 0.0, -16.0))
            _key_pose_bone(rig, "UpperArm_R", f1, (-36.0, 0.0, -12.0))
            _key_pose_bone(rig, "Forearm_R", f0, (-35.0, 0.0, 0.0))
            _key_pose_bone(rig, "Forearm_R", f_mid, (-72.0, 0.0, 0.0))
            _key_pose_bone(rig, "Forearm_R", f1, (-55.0, 0.0, 0.0))
            _key_pose_bone(rig, "UpperArm_L", f0, (-12.0, 0.0, 10.0))
            _key_pose_bone(rig, "UpperArm_L", f1, (-26.0, 0.0, 14.0))
            _key_facial_shape("HeroHead", "smile", f0, 0.35)
            _key_facial_shape("HeroHead", "jaw_open", f_mid, 0.4)
            _key_facial_shape("HeroHead", "jaw_open", f1, 0.1)

        _apply_blink(f0, f1)

    # 2. Object Interaction Keyframes
    narration_low = str(spec.get("narration", "") or spec.get("narration_sentence", "") or "").lower()
    if prop:
        if env_name == "airplane_cabin" and action != "expression_ear_react" and (not spec.get("camera_direction") or "headphone" in narration_low):
            # Headphones lifted smoothly from tray table toward chest height between hands
            prop.location = (0.05, -0.32, 0.74)
            prop.rotation_euler = (math.radians(78), 0.0, 0.0)
            prop.keyframe_insert(data_path="location", frame=f0)
            prop.keyframe_insert(data_path="rotation_euler", frame=f0)
            prop.location = (0.05, -0.18, 0.84)
            prop.rotation_euler = (math.radians(38), 0.0, 0.0)
            prop.keyframe_insert(data_path="location", frame=f_mid)
            prop.keyframe_insert(data_path="rotation_euler", frame=f_mid)
            prop.location = (0.05, -0.06, 0.91)
            prop.rotation_euler = (math.radians(12), 0.0, 0.0)
            prop.keyframe_insert(data_path="location", frame=f1)
            prop.keyframe_insert(data_path="rotation_euler", frame=f1)
        elif env_name == "anatomical_interior":
            # Air pressure molecules push against eardrum and then equalize
            for obj in bpy.data.objects:
                if obj.name.startswith("Molecule_"):
                    idx = int(obj.name.split("_")[1])
                    base_x = obj.location.x
                    obj.keyframe_insert(data_path="location", frame=f0)
                    obj.location.x = base_x + (0.16 if idx < 7 else 0.05)
                    obj.keyframe_insert(data_path="location", frame=f_mid)
                    obj.location.x = base_x + (0.06 if idx < 7 else -0.04)
                    obj.keyframe_insert(data_path="location", frame=f1)
            mem = bpy.data.objects.get("CutawayMembrane")
            if mem:
                mem.scale = (1.0, 1.0, 1.0)
                mem.keyframe_insert(data_path="scale", frame=f0)
                mem.scale = (1.0, 1.12, 1.12)
                mem.keyframe_insert(data_path="scale", frame=f_mid)
                mem.scale = (1.0, 1.0, 1.0)
                mem.keyframe_insert(data_path="scale", frame=f1)
        elif env_name == "space_cosmos":
            prop.rotation_euler = (0.0, 0.0, 0.0)
            prop.keyframe_insert(data_path="rotation_euler", frame=f0)
            prop.rotation_euler = (0.0, 0.0, math.tau * 0.65)
            prop.keyframe_insert(data_path="rotation_euler", frame=f1)

    for sobj in bpy.data.objects:
        if sobj.name.startswith("ScriptObj_"):
            base_z = sobj.location.z
            sobj.keyframe_insert(data_path="location", frame=f0)
            sobj.keyframe_insert(data_path="rotation_euler", frame=f0)
            sobj.location.z = base_z + 0.05
            sobj.rotation_euler.z += math.radians(18)
            sobj.keyframe_insert(data_path="location", frame=f_mid)
            sobj.keyframe_insert(data_path="rotation_euler", frame=f_mid)
            sobj.location.z = base_z
            sobj.rotation_euler.z += math.radians(18)
            sobj.keyframe_insert(data_path="location", frame=f1)
            sobj.keyframe_insert(data_path="rotation_euler", frame=f1)

    # 3. Dynamic Camera Choreography & Focus Target (100% unobstructed angles)
    if spec.get("camera_direction") and cam and target:
        animate_directed_camera(spec, f0, f1)
    elif cam and target:
        if env_name == "airplane_cabin" and action == "expression_ear_react":
            # Unobstructed aisle 3/4 close-up reaction push-in (face + raised L hand + blue window)
            target.location = (0.02, 0.20, 1.06)
            cam.data.lens = 35.0
            cam.data.dof.aperture_fstop = 4.2
            cam_start, cam_end = (-0.42, -0.80, 1.20), (-0.30, -0.64, 1.14)
        elif env_name == "airplane_cabin":
            # Unobstructed cabin aisle medium shot framing passenger, tray headphones & window
            target.location = (0.14, 0.16, 0.96)
            cam.data.lens = 32.0
            cam.data.dof.aperture_fstop = 5.0
            cam_start, cam_end = (-0.64, -1.12, 1.32), (-0.42, -0.86, 1.18)
        elif env_name == "anatomical_interior":
            # Open-front cutaway view showing eardrum, ossicles, Eustachian tube & air molecules
            target.location = (0.14, 0.02, 1.08)
            cam.data.lens = 33.0
            cam.data.dof.aperture_fstop = 4.8
            cam_start, cam_end = (-0.12, -2.36, 1.14), (0.14, -2.04, 1.10)
        else:
            target.location = (0.0, 0.0, 1.28)
            cam.data.lens = 40.0
            cam_start, cam_end = (-0.55, -2.45, 1.45), (0.45, -2.05, 1.35)

        if cam_move == "orbit_left":
            cam_start, cam_end = cam_end, cam_start

        target.keyframe_insert(data_path="location", frame=f0)
        cam.location = cam_start
        cam.keyframe_insert(data_path="location", frame=f0)
        cam.location = cam_end
        cam.keyframe_insert(data_path="location", frame=f1)

    out_blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))


def _enable_cycles_gpu_if_available(scene: bpy.types.Scene) -> str:
    """Activate OPTIX/CUDA GPU in headless Blender if present; otherwise stay on CPU."""
    prefs = bpy.context.preferences.addons.get("cycles")
    if not prefs:
        scene.cycles.device = "CPU"
        return "CPU"

    c_prefs = prefs.preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            c_prefs.compute_device_type = backend
            c_prefs.get_devices()
            gpu_used = False
            for dev in c_prefs.devices:
                if dev.type in ("CUDA", "OPTIX"):
                    dev.use = True
                    gpu_used = True
                else:
                    dev.use = False
            if gpu_used:
                scene.cycles.device = "GPU"
                print(f"[scene_builder] Cycles GPU enabled ({backend})", flush=True)
                return f"GPU:{backend}"
        except Exception:
            continue

    scene.cycles.device = "CPU"
    print("[scene_builder] No CUDA/OptiX GPU found; using Cycles CPU.", flush=True)
    return "CPU"


def _setup_compositor(scene: bpy.types.Scene) -> None:
    """Add subtle Bloom/Glare and cinematic contrast via Blender Compositor."""
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()

    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"
    glare.threshold = 1.05
    glare.size = 6
    glare.mix = -0.65

    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], comp.inputs["Image"])


def render_scene(
    frames_dir: Path,
    quality: str,
    engine: str,
    width: int,
    height: int,
    fps: int,
    samples: int,
    use_compositor: bool,
    single_frame: int = 0,
    resume: bool = False,
) -> None:
    scene = bpy.context.scene
    frames_dir.mkdir(parents=True, exist_ok=True)

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(frames_dir / "frame_#####")
    scene.render.use_overwrite = not resume

    # Cinematic color management
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"

    if use_compositor:
        _setup_compositor(scene)
    else:
        scene.use_nodes = False

    scene.render.engine = engine
    if engine == "CYCLES":
        device = _enable_cycles_gpu_if_available(scene)
        scene.render.use_persistent_data = True
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.use_denoising = True
        scene.cycles.samples = samples
        if device == "CPU" and samples <= 16:
            # Fast ray-budget tuning so CPU Cycles previews complete well within CI limits
            scene.cycles.adaptive_threshold = 0.08
            scene.cycles.max_bounces = 2
            scene.cycles.diffuse_bounces = 1
            scene.cycles.glossy_bounces = 1
            scene.cycles.transmission_bounces = 1
            scene.cycles.transparent_max_bounces = 2
            scene.cycles.volume_bounces = 0
            scene.cycles.caustics_reflective = False
            scene.cycles.caustics_refractive = False
            scene.cycles.sample_clamp_indirect = 3.0
        else:
            scene.cycles.adaptive_threshold = 0.02 if quality == "high" else 0.04
            scene.cycles.max_bounces = 6
            scene.cycles.diffuse_bounces = 2
            scene.cycles.glossy_bounces = 3
            scene.cycles.transmission_bounces = 4
            scene.cycles.transparent_max_bounces = 4
    elif engine == "BLENDER_EEVEE_NEXT":
        scene.eevee.taa_render_samples = samples

    if single_frame > 0:
        scene.frame_set(single_frame)
        scene.render.filepath = str(frames_dir / f"check_{single_frame:05d}.png")
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


def main() -> None:
    args = _parse_args()
    if args.command == "build":
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        build_scene(spec, Path(args.out))
    elif args.command == "animate":
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        animate_scene(spec, Path(args.out))
    elif args.command == "render":
        render_scene(
            Path(args.frames_dir),
            quality=args.quality,
            engine=args.engine,
            width=args.width,
            height=args.height,
            fps=args.fps,
            samples=args.samples,
            use_compositor=args.compositor,
            single_frame=args.single_frame,
            resume=args.resume,
        )


if __name__ == "__main__":
    main()
