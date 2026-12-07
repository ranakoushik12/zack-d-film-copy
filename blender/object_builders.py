"""Procedural Blender 4.2+ 3D object builders driven by src/script_objects.py manifests."""

from __future__ import annotations

import math
from typing import Any

import bpy


def _obj_mat(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.35,
    metallic: float = 0.3,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
        if emission and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _hex_to_rgba(hex_str: str) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    if len(h) != 6:
        return (0.7, 0.75, 0.85, 1.0)
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, 1.0)


def _parent_mesh(obj: bpy.types.Object, parent: bpy.types.Object, mat: bpy.types.Material) -> None:
    obj.parent = parent
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)


def build_aircraft_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    body_mat = _obj_mat(f"{name}_Body", (0.78, 0.82, 0.88, 1.0), roughness=0.25, metallic=0.65)
    wing_mat = _obj_mat(f"{name}_Wing", (0.12, 0.24, 0.44, 1.0), roughness=0.35, metallic=0.5)
    glow_mat = _obj_mat(f"{name}_Cockpit", (0.0, 0.82, 1.0, 1.0), emission=(0.0, 0.82, 1.0, 1.0), emission_strength=1.8)

    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius=0.055, depth=0.36)
    _parent_mesh(bpy.context.active_object, root, body_mat)
    bpy.ops.mesh.primitive_cone_add(location=(0.22, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius1=0.055, radius2=0.005, depth=0.09)
    _parent_mesh(bpy.context.active_object, root, body_mat)
    bpy.ops.mesh.primitive_cube_add(location=(0.02, 0.0, -0.01), scale=(0.06, 0.24, 0.008))
    _parent_mesh(bpy.context.active_object, root, wing_mat)
    bpy.ops.mesh.primitive_cube_add(location=(-0.15, 0.0, 0.05), scale=(0.04, 0.008, 0.06))
    _parent_mesh(bpy.context.active_object, root, wing_mat)
    bpy.ops.mesh.primitive_uv_sphere_add(location=(0.15, 0.0, 0.032), radius=0.024)
    _parent_mesh(bpy.context.active_object, root, glow_mat)
    return root


def build_valve_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    metal = _obj_mat(f"{name}_Metal", (0.65, 0.70, 0.78, 1.0), roughness=0.24, metallic=0.85)
    disc_m = _obj_mat(f"{name}_Disc", (0.0, 0.88, 0.95, 1.0), emission=(0.0, 0.85, 0.95, 1.0), emission_strength=1.5)
    bpy.ops.mesh.primitive_torus_add(location=(0.0, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), major_radius=0.11, minor_radius=0.022)
    _parent_mesh(bpy.context.active_object, root, metal)
    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius=0.085, depth=0.018)
    _parent_mesh(bpy.context.active_object, root, disc_m)
    return root


def build_chamber_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    glass = _obj_mat(f"{name}_Glass", (0.2, 0.85, 1.0, 1.0), roughness=0.15, alpha=0.35)
    amber = _obj_mat(f"{name}_Amber", (1.0, 0.62, 0.12, 1.0), emission=(1.0, 0.62, 0.12, 1.0), emission_strength=1.6)
    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius=0.09, depth=0.22)
    _parent_mesh(bpy.context.active_object, root, glass)
    bpy.ops.mesh.primitive_uv_sphere_add(location=(-0.05, 0.0, 0.0), radius=0.032)
    _parent_mesh(bpy.context.active_object, root, amber)
    return root


def build_compound_from_blueprint(bp: dict[str, Any], name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc
    for pi, part in enumerate(bp.get("parts", [])):
        shape = part.get("shape", "box")
        pos = tuple(float(v) * 0.18 for v in part.get("pos", [0.0, 0.0, 0.0]))
        scale = tuple(float(v) * 0.18 for v in part.get("scale", [1.0, 1.0, 1.0]))
        rot = tuple(float(v) for v in part.get("rot", [0.0, 0.0, 0.0]))
        if shape == "cylinder":
            bpy.ops.mesh.primitive_cylinder_add(location=pos, rotation=rot, radius=0.5, depth=1.0)
        elif shape == "sphere":
            bpy.ops.mesh.primitive_uv_sphere_add(location=pos, rotation=rot, radius=0.55)
        elif shape == "torus":
            bpy.ops.mesh.primitive_torus_add(location=pos, rotation=rot, major_radius=0.65, minor_radius=0.08)
        elif shape == "cone":
            bpy.ops.mesh.primitive_cone_add(location=pos, rotation=rot, radius1=0.55, depth=1.0)
        else:
            bpy.ops.mesh.primitive_cube_add(location=pos, rotation=rot, size=1.0)
        obj = bpy.context.active_object
        obj.scale = scale
        rgba = _hex_to_rgba(str(part.get("color", "#8D99AE")))
        em_hex = part.get("emissive")
        em_rgba = _hex_to_rgba(str(em_hex)) if em_hex else None
        p_mat = _obj_mat(
            f"{name}_P{pi}",
            rgba,
            roughness=float(part.get("roughness", 0.32)),
            metallic=float(part.get("metallic", 0.6)),
            emission=em_rgba,
            emission_strength=float(part.get("emissive_intensity", 0.0)),
        )
        _parent_mesh(obj, root, p_mat)
    return root


def build_computer_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    slate = _obj_mat(f"{name}_Slate", (0.12, 0.14, 0.20, 1.0), roughness=0.28, metallic=0.75)
    screen = _obj_mat(f"{name}_Screen", (0.0, 0.85, 1.0, 1.0), emission=(0.0, 0.85, 1.0, 1.0), emission_strength=1.4)
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.08, 0.22), scale=(0.24, 0.015, 0.14))
    _parent_mesh(bpy.context.active_object, root, slate)
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.068, 0.22), scale=(0.22, 0.005, 0.12))
    _parent_mesh(bpy.context.active_object, root, screen)
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.08, 0.06), scale=(0.03, 0.02, 0.08))
    _parent_mesh(bpy.context.active_object, root, slate)
    bpy.ops.mesh.primitive_cube_add(location=(0.28, 0.06, 0.16), scale=(0.07, 0.13, 0.16))
    _parent_mesh(bpy.context.active_object, root, slate)
    return root


def build_mouse_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    slate = _obj_mat(f"{name}_Body", (0.14, 0.16, 0.22, 1.0), roughness=0.24, metallic=0.65)
    glow = _obj_mat(f"{name}_Cable", (0.0, 0.85, 1.0, 1.0), emission=(0.0, 0.85, 1.0, 1.0), emission_strength=1.2)
    bpy.ops.mesh.primitive_uv_sphere_add(location=(0.0, 0.0, 0.025), radius=0.045)
    m = bpy.context.active_object
    m.scale = (0.75, 1.25, 0.55)
    _parent_mesh(m, root, slate)
    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.12, 0.012), rotation=(math.radians(90), 0.0, 0.0), radius=0.004, depth=0.22)
    _parent_mesh(bpy.context.active_object, root, glow)
    return root


def build_submarine_prop(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.location = loc

    hull = _obj_mat(f"{name}_Hull", (0.14, 0.20, 0.28, 1.0), roughness=0.32, metallic=0.72)
    amber = _obj_mat(f"{name}_Tower", (0.95, 0.65, 0.14, 1.0), emission=(0.95, 0.65, 0.14, 1.0), emission_strength=0.9)
    bpy.ops.mesh.primitive_cylinder_add(location=(0.0, 0.0, 0.0), rotation=(0.0, math.radians(90), 0.0), radius=0.065, depth=0.38)
    _parent_mesh(bpy.context.active_object, root, hull)
    bpy.ops.mesh.primitive_cube_add(location=(0.04, 0.0, 0.075), scale=(0.045, 0.02, 0.045))
    _parent_mesh(bpy.context.active_object, root, hull)
    bpy.ops.mesh.primitive_cylinder_add(location=(0.05, 0.0, 0.13), radius=0.008, depth=0.06)
    _parent_mesh(bpy.context.active_object, root, amber)
    return root


def build_context_support(ctx_name: str, loc: tuple[float, float, float]) -> bpy.types.Object | None:
    if ctx_name == "sky_backdrop":
        cloud_m = _obj_mat("CtxSkyCloud", (0.95, 0.97, 1.0, 1.0), roughness=0.85, emission=(0.7, 0.85, 1.0, 1.0), emission_strength=0.4)
        bpy.ops.mesh.primitive_uv_sphere_add(location=(loc[0], loc[1] + 0.5, loc[2] - 0.15), radius=0.14)
        cl = bpy.context.active_object
        cl.name = "CtxSkyCloud_Main"
        cl.scale = (1.6, 0.7, 0.55)
        bpy.ops.object.shade_smooth()
        cl.data.materials.append(cloud_m)
        return cl
    if ctx_name == "runway_ground":
        tarmac_m = _obj_mat("CtxRunwayMat", (0.10, 0.12, 0.16, 1.0), roughness=0.85)
        bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, -0.02), scale=(2.5, 4.0, 0.02))
        rw = bpy.context.active_object
        rw.name = "CtxRunwayGround"
        rw.data.materials.append(tarmac_m)
        return rw
    if ctx_name == "desk_surface":
        desk_m = _obj_mat("CtxDeskMat", (0.14, 0.18, 0.26, 1.0), roughness=0.35, metallic=0.35)
        bpy.ops.mesh.primitive_cube_add(location=(loc[0], loc[1], loc[2] - 0.02), scale=(0.55, 0.35, 0.02))
        dk = bpy.context.active_object
        dk.name = "CtxDeskSurface"
        dk.data.materials.append(desk_m)
        return dk
    if ctx_name in ("ocean_water", "ocean_surface"):
        water_m = _obj_mat("CtxOceanWaterMat", (0.04, 0.36, 0.68, 1.0), roughness=0.12, alpha=0.42)
        bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, 1.05), scale=(2.8, 2.8, 1.15))
        wt = bpy.context.active_object
        wt.name = "CtxOceanWater"
        wt.data.materials.append(water_m)
        return wt
    if ctx_name == "road_ground":
        road_m = _obj_mat("CtxRoadMat", (0.10, 0.11, 0.14, 1.0), roughness=0.85)
        bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, -0.02), scale=(1.4, 4.0, 0.02))
        rd = bpy.context.active_object
        rd.name = "CtxRoadGround"
        rd.data.materials.append(road_m)
        return rd
    return None


def spawn_manifest_objects(spec: dict[str, Any]) -> list[bpy.types.Object]:
    """Build any script objects & validated companion contexts listed in spec."""
    blueprints = spec.get("object_blueprints", [])
    ctx_props = spec.get("context_props", [])
    env_name = spec.get("environment", "modern_room")
    spawned: list[bpy.types.Object] = []

    base_x, base_y, base_z = (-0.24, -0.28, 0.86) if env_name == "airplane_cabin" else (0.42, -0.25, 0.78)
    has_computer = any(b.get("object_id") == "computer" for b in blueprints)

    for cp in ctx_props:
        ctx_obj = build_context_support(cp, (base_x, base_y, base_z))
        if ctx_obj:
            spawned.append(ctx_obj)

    slot = 0
    for bp in blueprints:
        if bp.get("blender_skip"):
            continue
        oid = str(bp.get("object_id", "custom"))
        if has_computer and oid in ("mouse", "keyboard", "headphones"):
            loc = (base_x + 0.16 if oid == "mouse" else base_x - 0.16, base_y - 0.10, base_z)
        else:
            loc = (base_x + slot * 0.28, base_y, base_z + (0.28 if bp.get("placement") == "sky" else 0.0))
        obj_name = f"ScriptObj_{slot}_{oid}"
        if oid == "aircraft":
            obj = build_aircraft_prop(obj_name, loc)
        elif oid in ("submarine", "ship"):
            obj = build_submarine_prop(obj_name, loc)
        elif oid == "equalization_valve":
            obj = build_valve_prop(obj_name, loc)
        elif oid == "pressure_chamber":
            obj = build_chamber_prop(obj_name, loc)
        elif oid == "computer":
            obj = build_computer_prop(obj_name, loc)
        elif oid == "mouse":
            obj = build_mouse_prop(obj_name, loc)
        else:
            obj = build_compound_from_blueprint(bp, obj_name, loc)
        spawned.append(obj)
        slot += 1
    return spawned
