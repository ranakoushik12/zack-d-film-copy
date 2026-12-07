"""Reusable original stylized 3D human character builder & armature rig for Blender 4.2+.

Creates assets/characters/hero_character.blend with:
- Sculpted facial geometry (brow, nose, cheekbones, jaw, lips, ears, hair)
- Multi-part expressive glossy eyes (sclera, procedural iris, pupil, eyelids, brows)
- Anatomically coherent proportions (1.74m) and 5-finger articulated hands
- Layered clothing (t-shirt, collared open jacket, belt + buckle, jeans, sneakers)
- Procedural PBR materials (skin subsurface scattering, fabric bump, cornea coat)
- Full HeroRig armature (spine, head, arms, 10 finger bones, legs)
- Facial shape keys (blink, smile, surprised, frown, brow_raise, jaw_open)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import bpy
import bmesh
from mathutils import Vector


def _pbr_material(
    name: str,
    base_color: tuple[float, float, float, float],
    roughness: float = 0.5,
    metallic: float = 0.0,
    subsurface: float = 0.0,
    coat: float = 0.0,
    bump_scale: float = 0.0,
    bump_strength: float = 0.08,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if subsurface > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
            if "Subsurface Scale" in bsdf.inputs:
                bsdf.inputs["Subsurface Scale"].default_value = 0.015
        if coat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            if "Coat Roughness" in bsdf.inputs:
                bsdf.inputs["Coat Roughness"].default_value = 0.04
        if bump_scale > 0.0:
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = bump_scale
            noise.inputs["Detail"].default_value = 4.0
            bump = nt.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = bump_strength
            bump.inputs["Distance"].default_value = 0.005
            nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _make_iris_material(name: str = "HeroIrisMat") -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.36, 0.58, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.05
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 1.0
    return mat


def _assign_all_to_bone(obj: bpy.types.Object, armature: bpy.types.Object, bone_name: str) -> None:
    """Bind every vertex of obj cleanly to a specific bone via deterministic weight group."""
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add([v.index for v in obj.data.vertices], 1.0, "REPLACE")
    obj.parent = armature
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = armature


def _assign_z_split_weights(
    obj: bpy.types.Object,
    armature: bpy.types.Object,
    lower_bone: str,
    upper_bone: str,
    split_z: float,
    blend: float = 0.06,
) -> None:
    """Smoothly blend vertex weights between two bones across a world-Z hinge."""
    vg_lo = obj.vertex_groups.new(name=lower_bone)
    vg_hi = obj.vertex_groups.new(name=upper_bone)
    for v in obj.data.vertices:
        wz = (obj.matrix_world @ v.co).z
        t = max(0.0, min(1.0, (wz - (split_z - blend)) / (2.0 * blend)))
        if t > 0.0:
            vg_hi.add([v.index], t, "REPLACE")
        if 1.0 - t > 0.0:
            vg_lo.add([v.index], 1.0 - t, "REPLACE")
    obj.parent = armature
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = armature


def _make_capsule_limb(
    name: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    mat: bpy.types.Material,
    rings: int = 10,
    segments: int = 20,
) -> bpy.types.Object:
    """Create a smooth tapered capsule between p0 and p1 without pinched cone tips."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = v1 - v0
    length = axis.length
    if length < 1e-4:
        length = 0.01
        axis = Vector((0.0, 0.0, 1.0))

    bm = bmesh.new()
    cap_rings = 4
    ring_loops: list[list[bmesh.types.BMVert]] = []

    def add_ring(z_val: float, rad: float) -> None:
        verts = []
        for s in range(segments):
            ang = math.tau * s / segments
            verts.append(bm.verts.new((math.cos(ang) * rad, math.sin(ang) * rad, z_val)))
        ring_loops.append(verts)

    # Bottom hemisphere cap
    bottom_pole = bm.verts.new((0.0, 0.0, -r0))
    for ci in range(1, cap_rings):
        phi = (math.pi * 0.5) * (ci / cap_rings)
        add_ring(-math.cos(phi) * r0, math.sin(phi) * r0)

    # Tapered shaft with evenly spaced loop cuts
    for ri in range(rings + 1):
        t = ri / rings
        add_ring(t * length, r0 + (r1 - r0) * t)

    # Top hemisphere cap
    for ci in range(1, cap_rings):
        phi = (math.pi * 0.5) * (ci / cap_rings)
        add_ring(length + math.sin(phi) * r1, math.cos(phi) * r1)
    top_pole = bm.verts.new((0.0, 0.0, length + r1))

    # Connect faces cleanly
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new((bottom_pole, ring_loops[0][sn], ring_loops[0][s]))
    for li in range(len(ring_loops) - 1):
        cur_r = ring_loops[li]
        nxt_r = ring_loops[li + 1]
        for s in range(segments):
            sn = (s + 1) % segments
            bm.faces.new((cur_r[s], cur_r[sn], nxt_r[sn], nxt_r[s]))
    last_r = ring_loops[-1]
    for s in range(segments):
        sn = (s + 1) % segments
        bm.faces.new((last_r[s], last_r[sn], top_pole))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(f"{name}Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = v0
    quat = Vector((0.0, 0.0, 1.0)).rotation_difference(axis.normalized())
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = quat
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.materials.append(mat)
    return obj


def _make_smooth_mesh(
    name: str,
    prim_fn: object,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    subsurf_levels: int = 1,
    **kwargs: object,
) -> bpy.types.Object:
    prim_fn(location=location, **kwargs)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = rotation
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels
        bpy.ops.object.modifier_apply(modifier="Subsurf")
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


def _build_sculpted_head(
    skin_mat: bpy.types.Material,
    lip_mat: bpy.types.Material,
    hair_mat: bpy.types.Material,
    sclera_mat: bpy.types.Material,
    iris_mat: bpy.types.Material,
    pupil_mat: bpy.types.Material,
    armature: bpy.types.Object,
) -> bpy.types.Object:
    """Create sculpted head with nose, cheeks, lips, ears, expressive eyes, lids, brows & hair."""
    head_z = 1.56
    # Base cranium/jaw mesh sculpted in bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.115)
    for v in bm.verts:
        # Elongate vertically and taper lower jaw slightly
        v.co.z *= 1.18
        v.co.y *= 1.06
        if v.co.z < -0.02:
            jaw_t = min(1.0, abs(v.co.z + 0.02) / 0.11)
            v.co.x *= 1.0 - 0.24 * jaw_t
            if v.co.y < 0.0:
                v.co.y *= 1.0 - 0.10 * jaw_t
        # Subtle eye socket indentation
        for sx in (-0.042, 0.042):
            d_eye = math.hypot(v.co.x - sx, v.co.z - 0.015)
            if v.co.y < -0.06 and d_eye < 0.032:
                v.co.y += 0.014 * (1.0 - d_eye / 0.032)
        # Subtle brow ridge
        if v.co.y < -0.06 and 0.036 < v.co.z < 0.062 and abs(v.co.x) < 0.075:
            v.co.y -= 0.008
        # Cheekbone volume
        if v.co.y < -0.04 and -0.025 < v.co.z < 0.005 and 0.045 < abs(v.co.x) < 0.088:
            v.co.y -= 0.009

    mesh = bpy.data.meshes.new("HeroHeadMesh")
    bm.to_mesh(mesh)
    bm.free()

    head = bpy.data.objects.new("HeroHead", mesh)
    bpy.context.collection.objects.link(head)
    head.location = (0.0, 0.0, head_z)
    head.data.materials.append(skin_mat)
    for p in head.data.polygons:
        p.use_smooth = True

    # Add facial Shape Keys for expressive animation
    basis = head.shape_key_add(name="Basis", from_mix=False)
    sk_surprised = head.shape_key_add(name="surprised", from_mix=False)
    sk_smile = head.shape_key_add(name="smile", from_mix=False)
    sk_frown = head.shape_key_add(name="frown", from_mix=False)
    sk_jaw_open = head.shape_key_add(name="jaw_open", from_mix=False)

    for i, v in enumerate(head.data.vertices):
        co = basis.data[i].co
        # Surprised: brow area lifts, chin drops slightly
        if co.y < -0.05 and co.z > 0.03:
            sk_surprised.data[i].co = co + Vector((0.0, -0.003, 0.008))
        elif co.y < -0.04 and co.z < -0.06:
            sk_surprised.data[i].co = co + Vector((0.0, 0.004, -0.014))
        # Smile: cheeks lift up/outward
        if co.y < -0.04 and -0.05 < co.z < 0.0 and 0.03 < abs(co.x) < 0.085:
            sk_smile.data[i].co = co + Vector((math.copysign(0.005, co.x), -0.004, 0.007))
        # Frown: brows pull inward/down
        if co.y < -0.05 and 0.025 < co.z < 0.065 and abs(co.x) < 0.06:
            sk_frown.data[i].co = co + Vector((-math.copysign(0.004, co.x), -0.003, -0.007))
        # Jaw open
        if co.y < -0.02 and co.z < -0.055:
            sk_jaw_open.data[i].co = co + Vector((0.0, 0.006, -0.016))

    _assign_all_to_bone(head, armature, "Head")

    # Nose bridge + tip
    nose = _make_smooth_mesh(
        "HeroNose",
        bpy.ops.mesh.primitive_uv_sphere_add,
        (0.0, -0.118, head_z - 0.004),
        (0.016, 0.024, 0.022),
        skin_mat,
        rotation=(math.radians(14), 0.0, 0.0),
        segments=16,
        ring_count=12,
    )
    _assign_all_to_bone(nose, armature, "Head")

    # Upper & Lower Lips
    for l_name, lz, sx, sz in [
        ("HeroLipUpper", head_z - 0.046, 0.028, 0.009),
        ("HeroLipLower", head_z - 0.058, 0.024, 0.009),
    ]:
        lip = _make_smooth_mesh(
            l_name,
            bpy.ops.mesh.primitive_uv_sphere_add,
            (0.0, -0.106, lz),
            (sx, 0.015, sz),
            lip_mat,
            segments=16,
            ring_count=10,
        )
        _assign_all_to_bone(lip, armature, "Head")

    # Ears
    for side, sx in [("L", -0.112), ("R", 0.112)]:
        ear = _make_smooth_mesh(
            f"HeroEar_{side}",
            bpy.ops.mesh.primitive_uv_sphere_add,
            (sx, 0.008, head_z + 0.004),
            (0.015, 0.024, 0.036),
            skin_mat,
            rotation=(0.0, 0.0, math.radians(-12 if side == "L" else 12)),
            segments=14,
            ring_count=10,
        )
        _assign_all_to_bone(ear, armature, "Head")

    # Multi-part Expressive Eyes (Sclera + Iris + Pupil + Eyelids + Brows)
    for side, sx in [("L", -0.042), ("R", 0.042)]:
        eye_loc = (sx, -0.095, head_z + 0.016)
        sclera = _make_smooth_mesh(
            f"HeroEyeSclera_{side}",
            bpy.ops.mesh.primitive_uv_sphere_add,
            eye_loc,
            (0.020, 0.020, 0.020),
            sclera_mat,
            subsurf_levels=0,
            segments=20,
            ring_count=14,
        )
        _assign_all_to_bone(sclera, armature, "Head")

        iris = _make_smooth_mesh(
            f"HeroEyeIris_{side}",
            bpy.ops.mesh.primitive_uv_sphere_add,
            (sx, -0.111, head_z + 0.016),
            (0.011, 0.006, 0.011),
            iris_mat,
            subsurf_levels=0,
            segments=18,
            ring_count=12,
        )
        _assign_all_to_bone(iris, armature, "Head")

        pupil = _make_smooth_mesh(
            f"HeroEyePupil_{side}",
            bpy.ops.mesh.primitive_uv_sphere_add,
            (sx, -0.1155, head_z + 0.016),
            (0.0055, 0.004, 0.0055),
            pupil_mat,
            subsurf_levels=0,
            segments=14,
            ring_count=10,
        )
        _assign_all_to_bone(pupil, armature, "Head")

        # Upper Eyelid (wide-awake default opening, closes cleanly on blink shape key)
        lid = _make_smooth_mesh(
            f"HeroUpperLid_{side}",
            bpy.ops.mesh.primitive_uv_sphere_add,
            (sx, -0.096, head_z + 0.030),
            (0.022, 0.022, 0.011),
            skin_mat,
            subsurf_levels=0,
            segments=16,
            ring_count=10,
        )
        lid_basis = lid.shape_key_add(name="Basis", from_mix=False)
        lid_blink = lid.shape_key_add(name="blink", from_mix=False)
        eye_center_z = head_z + 0.016
        for vi, _ in enumerate(lid.data.vertices):
            bco = lid_basis.data[vi].co
            # Expand lid over entire sclera/iris/pupil when blink=1.0 so eyes close completely
            rel_x = bco.x - sx
            rel_z = bco.z - (head_z + 0.030)
            lid_blink.data[vi].co = Vector((
                sx + rel_x * 1.18,
                bco.y - 0.014,
                eye_center_z + rel_z * 2.5,
            ))
        _assign_all_to_bone(lid, armature, "Head")

        # Expressive Eyebrow (shape keys: brow_raise, frown)
        brow = _make_smooth_mesh(
            f"HeroBrow_{side}",
            bpy.ops.mesh.primitive_cube_add,
            (sx, -0.106, head_z + 0.048),
            (0.024, 0.008, 0.0055),
            hair_mat,
            rotation=(0.0, math.radians(-6 if side == "L" else 6), 0.0),
            subsurf_levels=1,
        )
        brow_basis = brow.shape_key_add(name="Basis", from_mix=False)
        brow_up = brow.shape_key_add(name="brow_raise", from_mix=False)
        brow_down = brow.shape_key_add(name="frown", from_mix=False)
        for vi, _ in enumerate(brow.data.vertices):
            co = brow_basis.data[vi].co
            brow_up.data[vi].co = co + Vector((0.0, 0.0, 0.011))
            brow_down.data[vi].co = co + Vector((-math.copysign(0.004, sx), 0.0, -0.007))
        _assign_all_to_bone(brow, armature, "Head")

    # Stylized Cohesive Hair Volume (smooth fitted dome + swept textured fringe, no separate balls)
    bm_hair = bmesh.new()
    bmesh.ops.create_uvsphere(bm_hair, u_segments=32, v_segments=24, radius=0.123)
    for v in bm_hair.verts:
        v.co.z *= 1.12
        v.co.y *= 1.06
        # Trim front face opening cleanly above brow while keeping temple side coverage solid
        if v.co.y < -0.035 and v.co.z < 0.045:
            v.co.y += 0.045 * (1.0 - max(0.0, (v.co.z + 0.06) / 0.11))
            v.co.z = max(v.co.z, 0.026)
        # Sculpted swept fringe wave across brow
        if v.co.y < -0.055 and 0.040 < v.co.z < 0.115:
            wave = 0.010 * math.sin(v.co.x * 24.0 + 0.8) + 0.012 * max(0.0, 1.0 - abs(v.co.x - 0.015) / 0.11)
            v.co.y -= wave
            v.co.z += 0.006 * max(0.0, 1.0 - abs(v.co.x - 0.02) / 0.10)
        # Subtle back/side thickness
        if v.co.y > 0.01 and v.co.z < -0.02:
            v.co.y += 0.012
            v.co.z = max(v.co.z, -0.075)
    hair_mesh = bpy.data.meshes.new("HeroHairMesh")
    bm_hair.to_mesh(hair_mesh)
    bm_hair.free()
    hair_cap = bpy.data.objects.new("HeroHairCap", hair_mesh)
    bpy.context.collection.objects.link(hair_cap)
    hair_cap.location = (0.0, 0.008, head_z + 0.022)
    for p in hair_cap.data.polygons:
        p.use_smooth = True
    hair_cap.data.materials.append(hair_mat)
    _assign_all_to_bone(hair_cap, armature, "Head")

    return head


def _build_hand_with_fingers(
    side: str,
    sx: float,
    hand_z: float,
    skin_mat: bpy.types.Material,
    armature: bpy.types.Object,
) -> None:
    """Build anatomical palm + 5 articulated fingers (thumb + 4 fingers) bound to finger bones."""
    sign = -1.0 if side == "L" else 1.0
    palm = _make_smooth_mesh(
        f"HeroPalm_{side}",
        bpy.ops.mesh.primitive_cube_add,
        (sx, 0.0, hand_z - 0.035),
        (0.016, 0.038, 0.042),
        skin_mat,
        subsurf_levels=1,
    )
    _assign_all_to_bone(palm, armature, f"Hand_{side}")

    # Thumb + 4 Fingers along Y
    finger_specs = [
        ("Thumb", sign * 0.016, -0.042, hand_z - 0.028, 0.048, 0.0085, (0.35, sign * 0.35, 0.0)),
        ("Index", 0.0, -0.028, hand_z - 0.085, 0.058, 0.0075, (0.0, 0.0, 0.0)),
        ("Mid", 0.0, -0.009, hand_z - 0.090, 0.064, 0.0078, (0.0, 0.0, 0.0)),
        ("Ring", 0.0, 0.010, hand_z - 0.086, 0.058, 0.0072, (0.0, 0.0, 0.0)),
        ("Pinky", 0.0, 0.028, hand_z - 0.078, 0.046, 0.0065, (0.0, 0.0, 0.0)),
    ]
    for fname, dx, dy, fz, flen, frad, frot in finger_specs:
        finger = _make_smooth_mesh(
            f"HeroFinger_{fname}_{side}",
            bpy.ops.mesh.primitive_cylinder_add,
            (sx + dx, dy, fz),
            (frad, frad, flen * 0.5),
            skin_mat,
            rotation=frot,
            subsurf_levels=1,
            vertices=12,
        )
        _assign_all_to_bone(finger, armature, f"{fname}_{side}")


def build_hero_character(out_blend: Path | None = None) -> bpy.types.Object:
    """Create the complete rigged stylized human character with facial expressions and outfit."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Procedural PBR Materials (calibrated for AgX / Cycles contrast — no chalky blow-out)
    skin_mat = _pbr_material("HeroSkinMat", (0.64, 0.41, 0.30, 1.0), roughness=0.48, subsurface=0.08, bump_scale=85.0, bump_strength=0.03)
    lip_mat = _pbr_material("HeroLipMat", (0.48, 0.22, 0.19, 1.0), roughness=0.35, subsurface=0.08)
    hair_mat = _pbr_material("HeroHairMat", (0.045, 0.030, 0.022, 1.0), roughness=0.68, bump_scale=160.0, bump_strength=0.14)
    sclera_mat = _pbr_material("HeroScleraMat", (0.94, 0.94, 0.96, 1.0), roughness=0.08, coat=1.0)
    iris_mat = _make_iris_material()
    pupil_mat = _pbr_material("HeroPupilMat", (0.01, 0.01, 0.015, 1.0), roughness=0.04, coat=1.0)
    tee_mat = _pbr_material("HeroTeeMat", (0.86, 0.88, 0.91, 1.0), roughness=0.84, bump_scale=160.0, bump_strength=0.08)
    jacket_mat = _pbr_material("HeroJacketMat", (0.08, 0.18, 0.36, 1.0), roughness=0.72, bump_scale=140.0, bump_strength=0.12)
    jeans_mat = _pbr_material("HeroJeansMat", (0.08, 0.13, 0.24, 1.0), roughness=0.86, bump_scale=180.0, bump_strength=0.14)
    belt_mat = _pbr_material("HeroBeltMat", (0.14, 0.09, 0.06, 1.0), roughness=0.55)
    buckle_mat = _pbr_material("HeroBuckleMat", (0.82, 0.84, 0.88, 1.0), roughness=0.18, metallic=0.95)
    shoe_mat = _pbr_material("HeroShoeMat", (0.72, 0.16, 0.18, 1.0), roughness=0.52)
    sole_mat = _pbr_material("HeroSoleMat", (0.90, 0.90, 0.92, 1.0), roughness=0.65)

    # Create Full Armature Skeleton (HeroRig)
    arm_data = bpy.data.armatures.new("HeroRigData")
    armature = bpy.data.objects.new("HeroRig", arm_data)
    bpy.context.collection.objects.link(armature)
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.mode_set(mode="EDIT")

    eb = arm_data.edit_bones

    def add_bone(name: str, head: tuple[float, float, float], tail: tuple[float, float, float], parent: str | None = None, connect: bool = False) -> bpy.types.EditBone:
        b = eb.new(name)
        b.head = Vector(head)
        b.tail = Vector(tail)
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        return b

    add_bone("Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.2))
    add_bone("Pelvis", (0.0, 0.0, 0.90), (0.0, 0.0, 1.04), "Root")
    add_bone("Spine", (0.0, 0.0, 1.04), (0.0, 0.0, 1.24), "Pelvis", True)
    add_bone("Chest", (0.0, 0.0, 1.24), (0.0, 0.0, 1.42), "Spine", True)
    add_bone("Neck", (0.0, 0.0, 1.42), (0.0, 0.0, 1.49), "Chest", True)
    add_bone("Head", (0.0, 0.0, 1.49), (0.0, 0.0, 1.72), "Neck", True)

    for side, sx in [("L", -1.0), ("R", 1.0)]:
        add_bone(f"Shoulder_{side}", (sx * 0.06, 0.0, 1.38), (sx * 0.21, 0.0, 1.38), "Chest")
        add_bone(f"UpperArm_{side}", (sx * 0.21, 0.0, 1.38), (sx * 0.24, 0.0, 1.12), f"Shoulder_{side}", True)
        add_bone(f"Forearm_{side}", (sx * 0.24, 0.0, 1.12), (sx * 0.25, 0.0, 0.88), f"UpperArm_{side}", True)
        add_bone(f"Hand_{side}", (sx * 0.25, 0.0, 0.88), (sx * 0.25, 0.0, 0.81), f"Forearm_{side}", True)

        # Articulated Finger Curl Bones
        for fname, dx, dy in [("Thumb", sx * 0.02, -0.04), ("Index", 0.0, -0.028), ("Mid", 0.0, -0.009), ("Ring", 0.0, 0.010), ("Pinky", 0.0, 0.028)]:
            add_bone(f"{fname}_{side}", (sx * 0.25 + dx, dy, 0.82), (sx * 0.25 + dx, dy, 0.76), f"Hand_{side}")

        add_bone(f"Thigh_{side}", (sx * 0.10, 0.0, 0.90), (sx * 0.10, 0.0, 0.50), "Pelvis")
        add_bone(f"Shin_{side}", (sx * 0.10, 0.0, 0.50), (sx * 0.10, 0.0, 0.08), f"Thigh_{side}", True)
        add_bone(f"Foot_{side}", (sx * 0.10, 0.0, 0.08), (sx * 0.10, -0.14, 0.03), f"Shin_{side}", True)

    bpy.ops.object.mode_set(mode="OBJECT")

    # Build Head, Eyes, Brows, Hair & Shape Keys
    _build_sculpted_head(skin_mat, lip_mat, hair_mat, sclera_mat, iris_mat, pupil_mat, armature)

    # Neck (smooth rounded capsule overlapping head & chest cleanly)
    neck = _make_capsule_limb("HeroNeck", (0.0, 0.005, 1.37), (0.0, 0.005, 1.50), 0.052, 0.046, skin_mat, rings=6, segments=20)
    _assign_z_split_weights(neck, armature, "Chest", "Head", split_z=1.45, blend=0.04)

    # Torso T-Shirt & Open Jacket (offset cleanly in X/Y to prevent coplanar z-fighting)
    torso = _make_capsule_limb("HeroTorsoTee", (0.0, 0.004, 0.98), (0.0, 0.004, 1.38), 0.122, 0.136, tee_mat, rings=10, segments=24)
    torso.scale = (1.10, 0.68, 1.0)
    bpy.context.view_layer.objects.active = torso
    bpy.ops.object.transform_apply(scale=True)
    _assign_z_split_weights(torso, armature, "Spine", "Chest", split_z=1.24)

    for side, sx in [("L", -0.108), ("R", 0.108)]:
        panel = _make_capsule_limb(f"HeroJacketPanel_{side}", (sx, -0.010, 0.98), (sx * 1.08, -0.004, 1.39), 0.068, 0.080, jacket_mat, rings=10, segments=18)
        panel.scale = (1.02, 1.22, 1.0)
        bpy.context.view_layer.objects.active = panel
        bpy.ops.object.transform_apply(scale=True)
        _assign_z_split_weights(panel, armature, "Spine", "Chest", split_z=1.24)

    jacket_back = _make_capsule_limb("HeroJacketBack", (0.0, 0.036, 0.99), (0.0, 0.030, 1.40), 0.128, 0.152, jacket_mat, rings=10, segments=24)
    jacket_back.scale = (1.16, 0.64, 1.0)
    bpy.context.view_layer.objects.active = jacket_back
    bpy.ops.object.transform_apply(scale=True)
    _assign_z_split_weights(jacket_back, armature, "Spine", "Chest", split_z=1.24)

    # Belt & Buckle (slim belt at waist, jeans extend up cleanly)
    belt = _make_capsule_limb("HeroBelt", (0.0, 0.0, 0.955), (0.0, 0.0, 0.985), 0.145, 0.145, belt_mat, rings=3, segments=24)
    belt.scale = (1.14, 0.76, 1.0)
    bpy.context.view_layer.objects.active = belt
    bpy.ops.object.transform_apply(scale=True)
    _assign_all_to_bone(belt, armature, "Pelvis")
    buckle = _make_smooth_mesh("HeroBeltBuckle", bpy.ops.mesh.primitive_cube_add, (0.0, -0.114, 0.970), (0.030, 0.008, 0.020), buckle_mat, subsurf_levels=0)
    _assign_all_to_bone(buckle, armature, "Pelvis")

    # Pelvis / Hips (Denim up to belt line)
    hips = _make_smooth_mesh("HeroHips", bpy.ops.mesh.primitive_uv_sphere_add, (0.0, 0.0, 0.90), (0.160, 0.106, 0.085), jeans_mat, subsurf_levels=0, segments=24, ring_count=16)
    _assign_all_to_bone(hips, armature, "Pelvis")

    # Arms, Sleeves & Articulated 5-Finger Hands (continuous overlapping capsule joints!)
    for side, sign in [("L", -1.0), ("R", 1.0)]:
        shoulder_cap = _make_smooth_mesh(f"HeroShoulder_{side}", bpy.ops.mesh.primitive_uv_sphere_add, (sign * 0.195, 0.0, 1.37), (0.064, 0.062, 0.062), jacket_mat, subsurf_levels=0, segments=18, ring_count=12)
        _assign_z_split_weights(shoulder_cap, armature, "Chest", f"UpperArm_{side}", split_z=1.35, blend=0.05)

        upper_arm = _make_capsule_limb(f"HeroUpperArm_{side}", (sign * 0.21, 0.0, 1.38), (sign * 0.24, 0.0, 1.12), 0.056, 0.048, jacket_mat)
        _assign_all_to_bone(upper_arm, armature, f"UpperArm_{side}")

        forearm = _make_capsule_limb(f"HeroForearm_{side}", (sign * 0.24, 0.0, 1.12), (sign * 0.25, 0.0, 0.88), 0.044, 0.034, skin_mat)
        _assign_all_to_bone(forearm, armature, f"Forearm_{side}")

        _build_hand_with_fingers(side, sign * 0.25, 0.88, skin_mat, armature)

        # Continuous Legs (Thigh -> smooth Knee Sphere -> Shin -> Sneaker grounded at z=0)
        thigh = _make_capsule_limb(f"HeroThigh_{side}", (sign * 0.10, 0.0, 0.90), (sign * 0.10, 0.0, 0.50), 0.078, 0.060, jeans_mat)
        _assign_all_to_bone(thigh, armature, f"Thigh_{side}")

        knee_cap = _make_smooth_mesh(f"HeroKnee_{side}", bpy.ops.mesh.primitive_uv_sphere_add, (sign * 0.10, 0.0, 0.50), (0.061, 0.061, 0.061), jeans_mat, subsurf_levels=0, segments=16, ring_count=12)
        _assign_z_split_weights(knee_cap, armature, f"Shin_{side}", f"Thigh_{side}", split_z=0.50, blend=0.04)

        shin = _make_capsule_limb(f"HeroShin_{side}", (sign * 0.10, 0.0, 0.50), (sign * 0.10, 0.0, 0.08), 0.056, 0.042, jeans_mat)
        _assign_all_to_bone(shin, armature, f"Shin_{side}")

        shoe = _make_smooth_mesh(f"HeroShoe_{side}", bpy.ops.mesh.primitive_uv_sphere_add, (sign * 0.10, -0.045, 0.052), (0.058, 0.115, 0.042), shoe_mat, subsurf_levels=0, segments=18, ring_count=12)
        _assign_all_to_bone(shoe, armature, f"Foot_{side}")

        sole = _make_smooth_mesh(f"HeroSole_{side}", bpy.ops.mesh.primitive_cube_add, (sign * 0.10, -0.045, 0.015), (0.060, 0.118, 0.015), sole_mat, subsurf_levels=1)
        _assign_all_to_bone(sole, armature, f"Foot_{side}")

    if out_blend:
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    return armature


if __name__ == "__main__":
    import sys
    out = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv else Path("assets/characters/hero_character.blend")
    build_hero_character(out)
