"""Story-matched 3D environment builders with procedural PBR materials for Blender Cycles."""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy


def _env_material(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    bump_scale: float = 0.0,
    bump_strength: float = 0.1,
    subsurface: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if subsurface > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
        if emission and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        if bump_scale > 0.0:
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = bump_scale
            noise.inputs["Detail"].default_value = 5.0
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.01
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _wood_material(name: str = "WoodGrainMat") -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Roughness"].default_value = 0.38
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.inputs["Scale"].default_value = 4.5
        wave.inputs["Distortion"].default_value = 6.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (0.28, 0.15, 0.07, 1.0)
        ramp.color_ramp.elements[1].color = (0.48, 0.28, 0.14, 1.0)
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.12
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _add_box(name: str, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, rot: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    return obj


def setup_world_sky(env_name: str) -> None:
    """Configure realistic sky or atmospheric world illumination (no empty black void unless space)."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("SceneWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    if env_name == "space_cosmos":
        bg.inputs["Color"].default_value = (0.008, 0.012, 0.028, 1.0)
        bg.inputs["Strength"].default_value = 0.6
    elif env_name == "anatomical_interior":
        bg.inputs["Color"].default_value = (0.04, 0.012, 0.022, 1.0)
        bg.inputs["Strength"].default_value = 0.45
    elif env_name == "airplane_cabin":
        bg.inputs["Color"].default_value = (0.12, 0.24, 0.42, 1.0)
        bg.inputs["Strength"].default_value = 0.28
    else:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(28 if env_name == "historical_courtyard" else 36)
        sky.sun_rotation = math.radians(42)
        bg.inputs["Strength"].default_value = 0.75
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])


def build_airplane_cabin() -> dict[str, Any]:
    """Detailed commercial airplane cabin: seats, windows, clouds outside, bins, tray table & headphones."""
    setup_world_sky("airplane_cabin")

    carpet_mat = _env_material("CabinCarpet", (0.06, 0.09, 0.16, 1.0), roughness=0.92, bump_scale=120.0, bump_strength=0.18)
    wall_mat = _env_material("CabinWall", (0.34, 0.38, 0.45, 1.0), roughness=0.42, bump_scale=40.0, bump_strength=0.04)
    seat_mat = _env_material("CabinSeatFabric", (0.09, 0.18, 0.38, 1.0), roughness=0.80, bump_scale=150.0, bump_strength=0.14)
    trim_mat = _env_material("CabinTrimDark", (0.10, 0.12, 0.16, 1.0), roughness=0.45, metallic=0.3)
    tray_mat = _env_material("TrayPlastic", (0.58, 0.60, 0.64, 1.0), roughness=0.32)
    win_glow = _env_material("WindowDaylight", (0.22, 0.56, 0.96, 1.0), emission=(0.24, 0.58, 0.96, 1.0), emission_strength=1.4)
    led_mat = _env_material("CabinCeilingLED", (1.0, 0.92, 0.78, 1.0), emission=(1.0, 0.90, 0.75, 1.0), emission_strength=2.2)
    cloud_mat = _env_material("ExteriorCloud", (0.95, 0.96, 1.0, 1.0), roughness=0.9, emission=(0.75, 0.85, 0.98, 1.0), emission_strength=0.7)

    # Cabin Floor & Ceiling
    _add_box("CabinFloor", (0.0, 0.0, -0.05), (1.8, 3.2, 0.05), carpet_mat)
    _add_box("CabinCeiling", (0.0, 0.0, 2.35), (1.7, 3.2, 0.06), wall_mat)

    # Fuselage Side & Back Walls
    _add_box("CabinWall_Right", (1.15, 0.0, 1.15), (0.08, 3.2, 1.2), wall_mat)
    _add_box("CabinWall_Left", (-1.35, 0.0, 1.15), (0.08, 3.2, 1.2), wall_mat)
    _add_box("CabinBulkheadBack", (0.0, 2.4, 1.15), (1.4, 0.08, 1.2), wall_mat)

    # Overhead Luggage Bins + Warm LED Strip
    for sx in (-0.95, 0.82):
        _add_box(f"OverheadBin_{sx}", (sx, 0.0, 2.02), (0.36, 3.0, 0.28), wall_mat)
        _add_box(f"CabinLED_{sx}", (sx * 0.65, 0.0, 2.28), (0.04, 2.8, 0.02), led_mat)

    # 3 Oval Passenger Windows on Right Fuselage Wall + Clouds outside
    for wi, wy in enumerate([-0.65, 0.22, 1.10]):
        _add_box(f"WindowFrame_{wi}", (1.05, wy, 1.18), (0.04, 0.24, 0.30), trim_mat)
        _add_box(f"WindowSkyPane_{wi}", (1.03, wy, 1.18), (0.02, 0.20, 0.26), win_glow)
        bpy.ops.mesh.primitive_uv_sphere_add(location=(1.00, wy + 0.02, 1.05), segments=14, ring_count=10)
        cl = bpy.context.active_object
        cl.name = f"ExteriorCloud_{wi}"
        cl.scale = (0.02, 0.14, 0.06)
        bpy.ops.object.shade_smooth()
        cl.data.materials.append(cloud_mat)

    # Hero Row (y=0.25) + Window-side Next Row Forward (y=-1.05, offset clear of camera path!)
    seat_positions = [(0.05, 0.25), (0.62, 0.25), (0.62, -1.05)]
    for idx, (sx, sy) in enumerate(seat_positions):
        prefix = f"Seat_{idx}"
        _add_box(f"{prefix}_Base", (sx, sy, 0.40), (0.23, 0.22, 0.07), seat_mat)
        _add_box(f"{prefix}_Back", (sx, sy + 0.18, 0.84), (0.23, 0.06, 0.42), seat_mat, rot=(math.radians(-8), 0.0, 0.0))
        _add_box(f"{prefix}_Headrest", (sx, sy + 0.21, 1.18), (0.16, 0.05, 0.10), trim_mat)
        for arm_x in (-0.23, 0.23):
            _add_box(f"{prefix}_Arm_{arm_x}", (sx + arm_x, sy + 0.02, 0.58), (0.03, 0.19, 0.03), trim_mat)

    # Open Tray Table in front of Hero Seat (unobstructed from aisle camera)
    _add_box("HeroTrayTable", (0.05, -0.32, 0.70), (0.22, 0.15, 0.015), tray_mat)

    # Interactive Props: Detailed Over-Ear Headphones on Tray Table
    hp_mat = _env_material("PropHeadphones", (0.12, 0.14, 0.18, 1.0), roughness=0.25, metallic=0.65)
    hp_accent = _env_material("PropHeadphoneAccent", (0.0, 0.78, 0.95, 1.0), roughness=0.2, emission=(0.0, 0.65, 0.90, 1.0), emission_strength=1.5)

    hp_root = bpy.data.objects.new("InteractiveProp", None)
    bpy.context.collection.objects.link(hp_root)
    hp_root.location = (0.05, -0.32, 0.74)
    hp_root.scale = (0.56, 0.56, 0.56)
    hp_root.rotation_euler = (math.radians(78), 0.0, 0.0)

    bpy.ops.mesh.primitive_torus_add(location=(0.0, 0.0, 0.06), major_radius=0.11, minor_radius=0.016)
    band = bpy.context.active_object
    band.name = "PropHP_Band"
    band.parent = hp_root
    bpy.ops.object.shade_smooth()
    band.data.materials.append(hp_mat)

    for sx in (-0.11, 0.11):
        bpy.ops.mesh.primitive_cylinder_add(location=(sx, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius=0.055, depth=0.035)
        cup = bpy.context.active_object
        cup.name = f"PropHP_Cup_{sx}"
        cup.parent = hp_root
        bpy.ops.object.shade_smooth()
        cup.data.materials.append(hp_accent if sx > 0 else hp_mat)

    # Cinematic 3-Point Cabin Lighting (calibrated so skin & seats keep rich contrast)
    bpy.ops.object.light_add(type="AREA", location=(0.92, -0.15, 1.32), rotation=(math.radians(15), math.radians(74), 0.0))
    win_light = bpy.context.active_object
    win_light.name = "WindowKeyLight"
    win_light.data.energy = 42.0
    win_light.data.size = 0.75
    win_light.data.color = (0.78, 0.90, 1.0)

    bpy.ops.object.light_add(type="AREA", location=(-0.55, -0.75, 1.95), rotation=(math.radians(48), 0.0, math.radians(-22)))
    overhead = bpy.context.active_object
    overhead.name = "CabinOverheadFill"
    overhead.data.energy = 32.0
    overhead.data.size = 1.1
    overhead.data.color = (1.0, 0.90, 0.78)

    bpy.ops.object.light_add(type="AREA", location=(-0.75, 0.65, 1.45), rotation=(math.radians(-30), math.radians(-60), 0.0))
    rim = bpy.context.active_object
    rim.name = "CabinRimLight"
    rim.data.energy = 26.0
    rim.data.size = 0.8
    rim.data.color = (0.45, 0.75, 1.0)

    return {"hero_pose": "seated_cabin", "hero_loc": (0.05, 0.22, -0.44), "prop_obj": hp_root}


def build_modern_room() -> dict[str, Any]:
    """Detailed sunlit modern room with oak floor, framed window, desk, books, lamp & plant."""
    setup_world_sky("modern_room")

    floor_mat = _wood_material("OakFloorMat")
    wall_mat = _env_material("RoomWallMat", (0.88, 0.86, 0.82, 1.0), roughness=0.72, bump_scale=30.0, bump_strength=0.04)
    desk_mat = _wood_material("DeskWoodMat")
    rug_mat = _env_material("RugMat", (0.20, 0.34, 0.44, 1.0), roughness=0.95, bump_scale=160.0, bump_strength=0.16)
    lamp_mat = _env_material("LampShadeMat", (0.95, 0.85, 0.65, 1.0), emission=(1.0, 0.88, 0.62, 1.0), emission_strength=2.2)
    leaf_mat = _env_material("PlantLeafMat", (0.14, 0.46, 0.20, 1.0), roughness=0.45, subsurface=0.2)
    win_mat = _env_material("RoomWindowSky", (0.75, 0.90, 1.0, 1.0), emission=(0.8, 0.92, 1.0, 1.0), emission_strength=3.0)

    _add_box("RoomFloor", (0.0, 0.0, -0.05), (3.5, 3.5, 0.05), floor_mat)
    _add_box("RoomRug", (0.0, 0.1, 0.01), (1.4, 1.8, 0.01), rug_mat)
    _add_box("RoomBackWall", (0.0, 2.2, 1.5), (3.5, 0.08, 1.6), wall_mat)
    _add_box("RoomSideWall", (2.1, 0.0, 1.5), (0.08, 3.5, 1.6), wall_mat)
    _add_box("RoomWindow", (2.02, 0.4, 1.55), (0.03, 0.9, 0.7), win_mat)

    # Desk + Lamp + Books + Plant
    _add_box("StudyDeskTop", (-0.85, 0.95, 0.74), (0.65, 0.38, 0.03), desk_mat)
    for lx in (-1.42, -0.28):
        _add_box(f"DeskLeg_{lx}", (lx, 0.95, 0.37), (0.04, 0.32, 0.37), desk_mat)
    bpy.ops.mesh.primitive_cone_add(location=(-1.25, 0.95, 1.08), radius1=0.14, radius2=0.07, depth=0.18)
    lamp = bpy.context.active_object
    lamp.name = "DeskLampShade"
    lamp.data.materials.append(lamp_mat)

    bpy.ops.mesh.primitive_uv_sphere_add(location=(-0.45, 0.95, 0.92), segments=14, ring_count=10)
    plant = bpy.context.active_object
    plant.name = "DeskPlant"
    plant.scale = (0.14, 0.14, 0.18)
    plant.data.materials.append(leaf_mat)

    # Interactive Book / Gadget Prop
    prop = _add_box("InteractiveProp", (0.0, -0.35, 0.95), (0.11, 0.08, 0.015), _env_material("PropTablet", (0.15, 0.18, 0.24, 1.0), roughness=0.2, metallic=0.8))

    bpy.ops.object.light_add(type="AREA", location=(1.8, 0.2, 1.7), rotation=(math.radians(25), math.radians(72), 0.0))
    sun_win = bpy.context.active_object
    sun_win.name = "RoomWindowSun"
    sun_win.data.energy = 240.0
    sun_win.data.size = 1.4
    sun_win.data.color = (1.0, 0.95, 0.88)

    bpy.ops.object.light_add(type="AREA", location=(-1.5, -1.8, 2.2), rotation=(math.radians(48), 0.0, math.radians(-30)))
    fill = bpy.context.active_object
    fill.name = "RoomSoftFill"
    fill.data.energy = 110.0
    fill.data.size = 2.0
    fill.data.color = (0.8, 0.9, 1.0)

    return {"hero_pose": "standing_explain", "hero_loc": (0.0, 0.0, 0.0), "prop_obj": prop}


def build_anatomical_interior() -> dict[str, Any]:
    """True 3D open-front cutaway: ear canal, bulging translucent eardrum, ossicles & Eustachian tube."""
    setup_world_sky("anatomical_interior")

    tissue_mat = _env_material("TissueWallMat", (0.48, 0.12, 0.16, 1.0), roughness=0.45, subsurface=0.18, bump_scale=24.0, bump_strength=0.16)
    rim_cut_mat = _env_material("TissueCutRimMat", (0.72, 0.28, 0.28, 1.0), roughness=0.55)
    membrane_mat = _env_material("MembraneMat", (0.95, 0.74, 0.58, 1.0), roughness=0.22, subsurface=0.25, emission=(0.85, 0.45, 0.30, 1.0), emission_strength=0.35, alpha=0.78)
    bone_mat = _env_material("OssicleBoneMat", (0.92, 0.88, 0.78, 1.0), roughness=0.36, subsurface=0.1)
    nerve_mat = _env_material("NeuralSignalMat", (0.0, 0.85, 1.0, 1.0), emission=(0.0, 0.88, 1.0, 1.0), emission_strength=3.0)
    pressure_mat = _env_material("PressureParticleMat", (1.0, 0.55, 0.12, 1.0), emission=(1.0, 0.58, 0.12, 1.0), emission_strength=2.6)

    # Smooth Curved Open-Front Cutaway Canal & Middle-Ear Chamber (bmesh C-shell open toward -Y camera)
    bm_ch = bmesh.new()
    u_steps = 28
    x_half = 1.40
    rad = 0.64
    thick = 0.08
    rings_xy = []
    for xi, x_val in enumerate((-x_half, -0.45, 0.0, 0.55, x_half)):
        inner_v = []
        outer_v = []
        for ui in range(u_steps + 1):
            ang = math.radians(-80 + 180 * (ui / u_steps))  # Smooth arc around bottom/back/top, open toward -Y!
            cy = 0.14 + math.cos(ang) * rad
            cz = 1.10 + math.sin(ang) * rad
            cy_out = 0.14 + math.cos(ang) * (rad + thick)
            cz_out = 1.10 + math.sin(ang) * (rad + thick)
            inner_v.append(bm_ch.verts.new((x_val, cy, cz)))
            outer_v.append(bm_ch.verts.new((x_val, cy_out, cz_out)))
        rings_xy.append((inner_v, outer_v))
    for xi in range(len(rings_xy) - 1):
        in0, out0 = rings_xy[xi]
        in1, out1 = rings_xy[xi + 1]
        for ui in range(u_steps):
            bm_ch.faces.new((in0[ui], in1[ui], in1[ui + 1], in0[ui + 1]))
            bm_ch.faces.new((out0[ui + 1], out1[ui + 1], out1[ui], out0[ui]))
    bmesh.ops.recalc_face_normals(bm_ch, faces=bm_ch.faces)
    ch_mesh = bpy.data.meshes.new("AnatomyChamberMesh")
    bm_ch.to_mesh(ch_mesh)
    bm_ch.free()
    chamber = bpy.data.objects.new("AnatomyChamber", ch_mesh)
    bpy.context.collection.objects.link(chamber)
    for p in chamber.data.polygons:
        p.use_smooth = True
    chamber.data.materials.append(tissue_mat)

    # Cutaway cross-section rim framing the canal & eardrum
    bpy.ops.mesh.primitive_torus_add(location=(0.0, 0.02, 1.10), rotation=(0.0, math.radians(90), 0.0), major_radius=0.52, minor_radius=0.045)
    eardrum_rim = bpy.context.active_object
    eardrum_rim.name = "EardrumAnnulus"
    bpy.ops.object.shade_smooth()
    eardrum_rim.data.materials.append(rim_cut_mat)

    # Tilted Translucent Eardrum (Tympanic Membrane) right at x=0 facing -Y/+X
    bpy.ops.mesh.primitive_cone_add(location=(0.02, 0.02, 1.10), rotation=(0.0, math.radians(90), 0.0), radius1=0.49, radius2=0.04, depth=0.14, vertices=36)
    eardrum = bpy.context.active_object
    eardrum.name = "CutawayMembrane"
    bpy.ops.object.shade_smooth()
    eardrum.data.materials.append(membrane_mat)

    # Middle-Ear Ossicle Bones (Malleus, Incus, Stapes stylized chain behind eardrum)
    for bi, (bx, by, bz, brot, bscale) in enumerate([
        (0.18, 0.06, 1.18, (0.0, 0.5, 0.0), (0.035, 0.035, 0.14)),
        (0.32, 0.08, 1.24, (0.2, -0.4, 0.0), (0.04, 0.04, 0.12)),
        (0.46, 0.06, 1.12, (0.0, 1.2, 0.0), (0.03, 0.03, 0.10)),
    ]):
        bpy.ops.mesh.primitive_cylinder_add(location=(bx, by, bz), rotation=brot, radius=1.0, depth=1.0, vertices=14)
        oss = bpy.context.active_object
        oss.name = f"Ossicle_{bi}"
        oss.scale = bscale
        bpy.ops.object.shade_smooth()
        oss.data.materials.append(bone_mat)

    # Eustachian Tube curving downward to equalize air pressure
    bpy.ops.mesh.primitive_cylinder_add(location=(0.56, 0.06, 0.68), rotation=(0.0, math.radians(-24), 0.0), radius=0.095, depth=0.68, vertices=20)
    tube = bpy.context.active_object
    tube.name = "EustachianTube"
    bpy.ops.object.shade_smooth()
    tube.data.materials.append(rim_cut_mat)

    # Glowing Cochlea Spiral + Neural Pathways on Right
    bpy.ops.mesh.primitive_torus_add(location=(0.72, 0.12, 1.12), rotation=(math.radians(78), 0.0, 0.0), major_radius=0.18, minor_radius=0.035)
    cochlea = bpy.context.active_object
    cochlea.name = "CochleaSpiral"
    bpy.ops.object.shade_smooth()
    cochlea.data.materials.append(nerve_mat)

    # Animated High-Pressure (Amber Left) & Equalizing Air (Cyan Right) Molecules
    molecules = bpy.data.objects.new("InteractiveProp", None)
    bpy.context.collection.objects.link(molecules)
    molecules.location = (0.0, -0.10, 1.10)
    for mi in range(14):
        side = -1.0 if mi < 7 else 1.0
        mx = side * (0.22 + (mi % 7) * 0.11)
        mz = ((mi % 5) - 2) * 0.12
        bpy.ops.mesh.primitive_uv_sphere_add(location=(mx, -0.08 + (mi % 3) * 0.07, mz), radius=0.048, segments=16, ring_count=12)
        mol = bpy.context.active_object
        mol.name = f"Molecule_{mi}"
        mol.parent = molecules
        bpy.ops.object.shade_smooth()
        mol.data.materials.append(pressure_mat if side < 0 else nerve_mat)

    bpy.ops.object.light_add(type="AREA", location=(-0.5, -2.0, 1.55), rotation=(math.radians(72), 0.0, math.radians(-14)))
    key = bpy.context.active_object
    key.name = "AnatomyKey"
    key.data.energy = 85.0
    key.data.size = 1.4
    key.data.color = (1.0, 0.92, 0.88)

    bpy.ops.object.light_add(type="AREA", location=(0.9, -1.6, 1.7), rotation=(math.radians(60), 0.0, math.radians(26)))
    rim = bpy.context.active_object
    rim.name = "AnatomyRim"
    rim.data.energy = 60.0
    rim.data.size = 1.1
    rim.data.color = (0.4, 0.85, 1.0)

    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0), "prop_obj": molecules}


def build_space_cosmos() -> dict[str, Any]:
    """Cinematic space environment: multi-layered planet, atmosphere halo, moon & stars."""
    setup_world_sky("space_cosmos")

    planet_mat = _env_material("PlanetSurface", (0.14, 0.42, 0.78, 1.0), roughness=0.55, bump_scale=12.0, bump_strength=0.22)
    atmo_mat = _env_material("AtmosphereRim", (0.28, 0.72, 1.0, 1.0), roughness=0.1, emission=(0.2, 0.65, 1.0, 1.0), emission_strength=1.2, alpha=0.22)
    moon_mat = _env_material("MoonSurface", (0.76, 0.78, 0.80, 1.0), roughness=0.82, bump_scale=24.0, bump_strength=0.25)
    star_mat = _env_material("StarMat", (1.0, 0.98, 0.92, 1.0), emission=(1.0, 0.97, 0.90, 1.0), emission_strength=6.0)

    bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, 0.0, 1.2), radius=0.68, segments=48, ring_count=32)
    planet = bpy.context.active_object
    planet.name = "HeroPlanet"
    bpy.ops.object.shade_smooth()
    planet.data.materials.append(planet_mat)

    bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, 0.0, 1.2), radius=0.72, segments=40, ring_count=24)
    atmo = bpy.context.active_object
    atmo.name = "PlanetAtmo"
    bpy.ops.object.shade_smooth()
    atmo.data.materials.append(atmo_mat)

    pivot = bpy.data.objects.new("InteractiveProp", None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = (0.0, 0.0, 1.2)
    bpy.ops.mesh.primitive_uv_sphere_add(location=(1.22, 0.0, 0.15), radius=0.16, segments=24, ring_count=16)
    moon = bpy.context.active_object
    moon.name = "HeroMoon"
    moon.parent = pivot
    bpy.ops.object.shade_smooth()
    moon.data.materials.append(moon_mat)

    for si in range(36):
        ang = si * 0.95
        r = 3.2 + (si % 5) * 0.8
        bpy.ops.mesh.primitive_uv_sphere_add(location=(math.cos(ang) * r, 3.0 + (si % 4) * 0.9, 0.4 + math.sin(ang * 1.4) * 1.8), radius=0.025)
        st = bpy.context.active_object
        st.name = f"Star_{si}"
        st.data.materials.append(star_mat)

    bpy.ops.object.light_add(type="SUN", location=(5.0, -3.0, 4.0), rotation=(math.radians(58), math.radians(20), math.radians(38)))
    sun = bpy.context.active_object
    sun.name = "SolarKey"
    sun.data.energy = 4.5
    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0), "prop_obj": pivot}


def build_historical_courtyard() -> dict[str, Any]:
    """Detailed stone colonnade, cobbled floor, arch lintel and warm brass lantern."""
    setup_world_sky("historical_courtyard")

    stone_mat = _env_material("StoneMat", (0.74, 0.68, 0.58, 1.0), roughness=0.82, bump_scale=32.0, bump_strength=0.22)
    cobble_mat = _env_material("CobbleMat", (0.48, 0.44, 0.39, 1.0), roughness=0.88, bump_scale=24.0, bump_strength=0.28)
    lantern_mat = _env_material("LanternGlow", (1.0, 0.72, 0.25, 1.0), emission=(1.0, 0.68, 0.20, 1.0), emission_strength=4.5)

    _add_box("CourtyardFloor", (0.0, 0.0, -0.05), (4.0, 4.0, 0.05), cobble_mat)
    for cx in (-1.2, 1.2):
        bpy.ops.mesh.primitive_cylinder_add(location=(cx, 1.2, 1.35), radius=0.20, depth=2.7, vertices=20)
        col = bpy.context.active_object
        col.name = f"StoneColumn_{cx}"
        col.data.materials.append(stone_mat)
    _add_box("StoneLintel", (0.0, 1.2, 2.82), (1.8, 0.28, 0.22), stone_mat)
    prop = _add_box("InteractiveProp", (0.0, -0.35, 0.95), (0.08, 0.08, 0.12), lantern_mat)

    bpy.ops.object.light_add(type="SUN", location=(3.0, -4.0, 5.0), rotation=(math.radians(48), 0.0, math.radians(32)))
    sun = bpy.context.active_object
    sun.name = "CourtyardSun"
    sun.data.energy = 3.2
    sun.data.color = (1.0, 0.92, 0.80)

    return {"hero_pose": "standing_explain", "hero_loc": (0.0, 0.0, 0.0), "prop_obj": prop}


from environments_context import CONTEXT_ENV_BUILDERS  # noqa: E402

ENV_BUILDERS = {
    "airplane_cabin": build_airplane_cabin,
    "modern_room": build_modern_room,
    "anatomical_interior": build_anatomical_interior,
    "space_cosmos": build_space_cosmos,
    "historical_courtyard": build_historical_courtyard,
    **CONTEXT_ENV_BUILDERS,
}
