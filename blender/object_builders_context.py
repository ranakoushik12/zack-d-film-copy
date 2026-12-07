"""Context-Aware 3D Subject & Prop Builders for Blender 4.2.3 LTS.

Builds detailed recognizable 3D assets (`Car`, `HumanBrain` with cortical folds,
`BrainActivity`, `Neurons`, `BrainCells`, `SkyAirplane`, `Submarine`) and
imports external GLB/GLTF/FBX/OBJ assets when available.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bpy


def _mat(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.4,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    subsurface: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if subsurface > 0.0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _smooth(obj: bpy.types.Object) -> None:
    if obj and obj.type == "MESH" and obj.data:
        for poly in obj.data.polygons:
            poly.use_smooth = True


def _make_root(name: str, loc: tuple[float, float, float]) -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=loc)
    root = bpy.context.active_object
    root.name = name
    return root


def _parent(obj: bpy.types.Object, root: bpy.types.Object) -> None:
    obj.parent = root


def import_external_asset(filepath: Path, root_name: str, loc: tuple[float, float, float]) -> bpy.types.Object | None:
    """Import GLB/GLTF/OBJ/FBX model into scene root if present on disk."""
    if not filepath.exists():
        return None
    before = set(bpy.data.objects)
    ext = filepath.suffix.lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(filepath))
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=str(filepath))
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(filepath))
    else:
        return None

    imported = [o for o in bpy.data.objects if o not in before]
    if not imported:
        return None
    root = _make_root(root_name, loc)
    for o in imported:
        if o.parent is None:
            o.parent = root
    return root


def build_car_prop(
    name: str = "CarMain",
    loc: tuple[float, float, float] = (0.0, 0.0, 0.0),
    is_driving: bool = False,
) -> bpy.types.Object:
    """Detailed grounded 3D sedan facing +Y with tires tangent to z=0."""
    root = _make_root(name, loc)

    paint_rgba = (0.72, 0.12, 0.12, 1.0) if is_driving else (0.14, 0.34, 0.62, 1.0)
    body_mat = _mat("CarPaint", paint_rgba, roughness=0.18, metallic=0.65)
    glass_mat = _mat("CarGlass", (0.06, 0.09, 0.12, 1.0), roughness=0.06, metallic=0.15)
    tire_mat = _mat("CarTire", (0.05, 0.05, 0.06, 1.0), roughness=0.82)
    rim_mat = _mat("CarRim", (0.78, 0.80, 0.84, 1.0), roughness=0.22, metallic=0.92)
    headlight_mat = _mat("HeadlightLED", (1.0, 0.98, 0.92, 1.0), 0.1, 0.0, (1.0, 0.96, 0.88, 1.0), 6.0)
    taillight_mat = _mat("TaillightLED", (0.95, 0.08, 0.06, 1.0), 0.2, 0.0, (0.95, 0.08, 0.05, 1.0), 4.0)
    trim_mat = _mat("CarTrim", (0.12, 0.12, 0.14, 1.0), roughness=0.45, metallic=0.4)

    # Lower chassis beveled
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.48))
    chassis = bpy.context.active_object
    chassis.name = f"{name}_Chassis"
    chassis.scale = (1.52, 3.32, 0.44)
    bev = chassis.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.08
    bev.segments = 3
    chassis.data.materials.append(body_mat)
    _smooth(chassis)
    _parent(chassis, root)

    # Cabin upper shell
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.15, 0.86))
    cabin = bpy.context.active_object
    cabin.name = f"{name}_Cabin"
    cabin.scale = (1.28, 1.68, 0.44)
    cbev = cabin.modifiers.new("Bevel", "BEVEL")
    cbev.width = 0.10
    cbev.segments = 3
    cabin.data.materials.append(body_mat)
    _smooth(cabin)
    _parent(cabin, root)

    # Flush wraparound cabin glass band (no protruding rotated boxes)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.15, 0.87))
    wrap_glass = bpy.context.active_object
    wrap_glass.name = f"{name}_CabinGlass"
    wrap_glass.scale = (1.30, 1.56, 0.25)
    gbev = wrap_glass.modifiers.new("GlassBevel", "BEVEL")
    gbev.width = 0.04
    gbev.segments = 2
    wrap_glass.data.materials.append(glass_mat)
    _smooth(wrap_glass)
    _parent(wrap_glass, root)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -0.15, 0.87))
    fb_glass = bpy.context.active_object
    fb_glass.name = f"{name}_FrontBackGlass"
    fb_glass.scale = (1.14, 1.70, 0.24)
    fb_glass.data.materials.append(glass_mat)
    _smooth(fb_glass)
    _parent(fb_glass, root)

    # Front grille + bumper
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.66, 0.40))
    grille = bpy.context.active_object
    grille.name = f"{name}_Grille"
    grille.scale = (0.78, 0.05, 0.18)
    grille.data.materials.append(trim_mat)
    _parent(grille, root)

    # Headlights & Taillights
    for side, sx in (("L", -0.52), ("R", 0.52)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 1.65, 0.50))
        hl = bpy.context.active_object
        hl.name = f"{name}_Headlight_{side}"
        hl.scale = (0.24, 0.06, 0.11)
        hl.data.materials.append(headlight_mat)
        _parent(hl, root)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, -1.65, 0.52))
        tl = bpy.context.active_object
        tl.name = f"{name}_Taillight_{side}"
        tl.scale = (0.26, 0.06, 0.10)
        tl.data.materials.append(taillight_mat)
        _parent(tl, root)

    # 4 Wheels (radius 0.31 at z=0.31 so tires sit flush on ground z=0.0)
    wheel_coords = [
        ("FL", -0.74, 1.02),
        ("FR", 0.74, 1.02),
        ("RL", -0.74, -1.02),
        ("RR", 0.74, -1.02),
    ]
    for wtag, wx, wy in wheel_coords:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(wx, wy, 0.31))
        axle = bpy.context.active_object
        axle.name = f"WheelAxle_{wtag}"
        _parent(axle, root)

        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.31, depth=0.22, location=(0.0, 0.0, 0.0))
        tire = bpy.context.active_object
        tire.name = f"CarWheel_{wtag}"
        tire.rotation_euler = (0.0, math.radians(90.0), 0.0)
        tire.data.materials.append(tire_mat)
        _smooth(tire)
        _parent(tire, axle)

        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.19, depth=0.23, location=(0.0, 0.0, 0.0))
        rim = bpy.context.active_object
        rim.name = f"CarRim_{wtag}"
        rim.rotation_euler = (0.0, math.radians(90.0), 0.0)
        rim.data.materials.append(rim_mat)
        _smooth(rim)
        _parent(rim, axle)

    return root


def build_brain_prop(
    name: str = "HumanBrain",
    loc: tuple[float, float, float] = (0.48, 0.0, 1.28),
    activity: bool = False,
) -> bpy.types.Object:
    """Anatomically recognizable 3D human brain with folded left/right hemispheres, cerebellum, and brainstem."""
    root = _make_root(name, loc)

    cortex_mat = _mat("BrainCortex", (0.86, 0.55, 0.54, 1.0), roughness=0.40, subsurface=0.32)
    cereb_mat = _mat("Cerebellum", (0.76, 0.45, 0.44, 1.0), roughness=0.45, subsurface=0.25)
    stem_mat = _mat("BrainStem", (0.88, 0.76, 0.68, 1.0), roughness=0.48, subsurface=0.20)
    folds_tex = bpy.data.textures.new("CorticalGyri", type="CLOUDS")
    folds_tex.noise_scale = 0.09
    folds_tex.noise_depth = 3

    # Left & right cerebral hemispheres separated by longitudinal fissure
    for htag, hx in (("L", -0.095), ("R", 0.095)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=24, radius=0.15, location=(hx, 0.0, 0.04))
        hemi = bpy.context.active_object
        hemi.name = f"{name}_Hemisphere_{htag}"
        hemi.scale = (0.74, 1.38, 0.96)
        sub = hemi.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = 1
        sub.render_levels = 2
        disp = hemi.modifiers.new("GyriFolds", "DISPLACE")
        disp.texture = folds_tex
        disp.strength = 0.022
        disp.mid_level = 0.5
        hemi.data.materials.append(cortex_mat)
        _smooth(hemi)
        _parent(hemi, root)

        # Temporal lobe bulge below laterally
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.075, location=(hx * 1.15, 0.04, -0.04))
        temp = bpy.context.active_object
        temp.name = f"{name}_Temporal_{htag}"
        temp.scale = (0.72, 1.25, 0.72)
        t_disp = temp.modifiers.new("TemporalFolds", "DISPLACE")
        t_disp.texture = folds_tex
        t_disp.strength = 0.015
        temp.data.materials.append(cortex_mat)
        _smooth(temp)
        _parent(temp, root)

        # Cerebellum lobes below posterior hemispheres
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.068, location=(hx * 0.72, -0.125, -0.075))
        cereb = bpy.context.active_object
        cereb.name = f"{name}_Cerebellum_{htag}"
        cereb.scale = (0.85, 0.82, 0.65)
        c_disp = cereb.modifiers.new("Folia", "DISPLACE")
        c_disp.texture = folds_tex
        c_disp.strength = 0.010
        cereb.data.materials.append(cereb_mat)
        _smooth(cereb)
        _parent(cereb, root)

    # Brainstem + Pons
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.032, depth=0.19, location=(0.0, -0.04, -0.145))
    stem = bpy.context.active_object
    stem.name = f"{name}_Brainstem"
    stem.rotation_euler = (math.radians(-18.0), 0.0, 0.0)
    stem.data.materials.append(stem_mat)
    _smooth(stem)
    _parent(stem, root)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=12, radius=0.044, location=(0.0, -0.02, -0.085))
    pons = bpy.context.active_object
    pons.name = f"{name}_Pons"
    pons.scale = (0.95, 0.90, 0.85)
    pons.data.materials.append(stem_mat)
    _smooth(pons)
    _parent(pons, root)

    if activity:
        pulse_mat = _mat("SynapticPulse", (0.25, 0.88, 1.0, 1.0), 0.2, 0.0, (0.25, 0.88, 1.0, 1.0), 6.5)
        for p_idx, p_loc in enumerate([(-0.08, 0.11, 0.08), (0.09, 0.06, 0.11), (-0.06, -0.08, 0.10), (0.08, -0.04, 0.06)]):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.022, location=p_loc)
            node = bpy.context.active_object
            node.name = f"{name}_ActivityNode_{p_idx}"
            node.data.materials.append(pulse_mat)
            _smooth(node)
            _parent(node, root)

    return root


def build_airplane_sky_prop(
    name: str = "SkyAirplane",
    loc: tuple[float, float, float] = (0.0, 0.0, 2.8),
    banking_deg: tuple[float, float, float] = (4.0, -10.0, 0.0),
) -> bpy.types.Object:
    """Crisp commercial jetliner proportioned for wide/tracking aerial sky shots."""
    root = _make_root(name, loc)
    root.rotation_euler = tuple(math.radians(a) for a in banking_deg)

    white_fuselage = _mat("PlaneWhite", (0.94, 0.96, 0.98, 1.0), roughness=0.22, metallic=0.30)
    wing_metal = _mat("WingSilver", (0.76, 0.80, 0.85, 1.0), roughness=0.25, metallic=0.65)
    livery_blue = _mat("LiveryBlue", (0.09, 0.28, 0.68, 1.0), roughness=0.24, metallic=0.40)
    cockpit_glass = _mat("CockpitGlass", (0.04, 0.07, 0.12, 1.0), roughness=0.08, metallic=0.2)
    engine_dark = _mat("EngineDark", (0.14, 0.15, 0.18, 1.0), roughness=0.35, metallic=0.8)

    # Main cylindrical fuselage along Y
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.24, depth=3.20, location=(0.0, 0.0, 0.0))
    fus = bpy.context.active_object
    fus.name = f"{name}_Fuselage"
    fus.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    fus.data.materials.append(white_fuselage)
    _smooth(fus)
    _parent(fus, root)

    # Tapered nose & tail cones
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.24, location=(0.0, 1.58, -0.02))
    nose = bpy.context.active_object
    nose.name = f"{name}_Nose"
    nose.scale = (0.98, 2.15, 0.92)
    nose.data.materials.append(white_fuselage)
    _smooth(nose)
    _parent(nose, root)

    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.24, radius2=0.04, depth=1.05, location=(0.0, -2.10, 0.04))
    tail = bpy.context.active_object
    tail.name = f"{name}_TailCone"
    tail.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    tail.data.materials.append(white_fuselage)
    _smooth(tail)
    _parent(tail, root)

    # Cockpit windshield band
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.56, 0.10))
    cockpit = bpy.context.active_object
    cockpit.name = f"{name}_Cockpit"
    cockpit.scale = (0.30, 0.28, 0.12)
    cockpit.data.materials.append(cockpit_glass)
    _parent(cockpit, root)

    # Swept main wings + turbofan engines
    for side, sx, sweep in (("L", -1.0, 18.0), ("R", 1.0, -18.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx * 1.15, -0.10, -0.05))
        wing = bpy.context.active_object
        wing.name = f"{name}_Wing_{side}"
        wing.scale = (1.95, 0.54, 0.06)
        wing.rotation_euler = (0.0, math.radians(-sx * 3.5), math.radians(sweep))
        wing.data.materials.append(wing_metal)
        _parent(wing, root)

        # Underwing jet engine pod
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.14, depth=0.62, location=(sx * 0.72, 0.10, -0.18))
        eng = bpy.context.active_object
        eng.name = f"{name}_Engine_{side}"
        eng.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        eng.data.materials.append(engine_dark)
        _smooth(eng)
        _parent(eng, root)

        # Horizontal tail stabilizer
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx * 0.45, -2.05, 0.08))
        hstab = bpy.context.active_object
        hstab.name = f"{name}_HStab_{side}"
        hstab.scale = (0.72, 0.28, 0.04)
        hstab.rotation_euler = (0.0, 0.0, math.radians(sweep * 1.1))
        hstab.data.materials.append(livery_blue)
        _parent(hstab, root)

    # Vertical tail fin
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, -2.02, 0.44))
    vfin = bpy.context.active_object
    vfin.name = f"{name}_TailFin"
    vfin.scale = (0.06, 0.56, 0.72)
    vfin.rotation_euler = (math.radians(-22.0), 0.0, 0.0)
    vfin.data.materials.append(livery_blue)
    _parent(vfin, root)

    return root


def build_neuron_prop(name: str = "NeuronCluster", loc: tuple[float, float, float] = (0.0, 0.0, 1.05)) -> bpy.types.Object:
    """Microscopic 3D neuron with soma, nucleus, branching dendrites, and myelin axon."""
    root = _make_root(name, loc)
    soma_mat = _mat("NeuronSoma", (0.14, 0.62, 0.88, 1.0), 0.25, 0.0, (0.08, 0.42, 0.70, 1.0), 1.4)
    signal_mat = _mat("AxonSignal", (0.55, 0.96, 1.0, 1.0), 0.1, 0.0, (0.45, 0.92, 1.0, 1.0), 6.0)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=0.22, location=(0.0, 0.0, 0.0))
    soma = bpy.context.active_object
    soma.name = f"{name}_Soma"
    soma.data.materials.append(soma_mat)
    _smooth(soma)
    _parent(soma, root)

    # Axon cylinder
    bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.045, depth=1.6, location=(0.85, 0.0, 0.0))
    axon = bpy.context.active_object
    axon.name = f"{name}_Axon"
    axon.rotation_euler = (0.0, math.radians(90.0), 0.0)
    axon.data.materials.append(soma_mat)
    _smooth(axon)
    _parent(axon, root)

    # Dendrite branches
    for d_idx, ang in enumerate((-55, -20, 25, 65, 130)):
        rad = math.radians(ang)
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12,
            radius=0.025,
            depth=0.55,
            location=(-0.28 * math.cos(rad), 0.28 * math.sin(rad), 0.12 * math.sin(d_idx)),
        )
        den = bpy.context.active_object
        den.name = f"{name}_Dendrite_{d_idx}"
        den.rotation_euler = (0.0, math.radians(90.0), -rad)
        den.data.materials.append(signal_mat if d_idx % 2 == 0 else soma_mat)
        _smooth(den)
        _parent(den, root)

    return root


def spawn_context_subjects(spec: dict[str, Any], models_dir: Path | None = None) -> list[str]:
    """Spawn subject-accurate 3D Blender assets matching the planned scene context."""
    spawned: list[str] = []
    main_subj = str(spec.get("main_subject", "") or "")
    env_name = str(spec.get("environment", "modern_room") or "modern_room")
    placements = spec.get("object_placements", {}) or {}
    pose_info = spec.get("pose_details", {}) or {}

    # Check if an external GLB/OBJ/FBX exists matching subject
    if models_dir and models_dir.exists():
        for asset in spec.get("required_3d_assets", []):
            p_str = str(asset.get("path", ""))
            if asset.get("source_type") == "imported_model" and p_str and not p_str.startswith("procedural://"):
                p = Path(p_str)
                if p.exists():
                    loc = tuple(placements.get(asset.get("asset_name", ""), {}).get("location", [0.0, 0.0, 0.0]))
                    res = import_external_asset(p, f"Imported_{asset['asset_name']}", loc)
                    if res:
                        spawned.append(res.name)
                        return spawned

    if main_subj == "car":
        car_loc = tuple(placements.get("car", {}).get("location", [0.0, 0.0, 0.0]))
        car_loc = (float(car_loc[0]), float(car_loc[1]), 0.0)
        is_driving = env_name in ("highway", "city_street")
        build_car_prop(name="CarMain", loc=car_loc, is_driving=is_driving)
        spawned.append("CarMain")

    elif main_subj in ("human_brain", "brain_activity"):
        default_x = 0.48 if pose_info.get("character_present", True) else 0.0
        default_z = 1.28 if pose_info.get("character_present", True) else 1.15
        b_loc = tuple(placements.get(main_subj, {}).get("location", [default_x, 0.0, default_z]))
        build_brain_prop(
            name="HumanBrain",
            loc=(float(b_loc[0]), float(b_loc[1]), float(b_loc[2])),
            activity=(main_subj == "brain_activity"),
        )
        spawned.append("HumanBrain")

    elif main_subj == "airplane" and env_name in ("outdoor_sky", "runway_airport"):
        z_alt = 2.8 if env_name == "outdoor_sky" else 0.24
        p_loc = tuple(placements.get("airplane", {}).get("location", [0.0, 0.0, z_alt]))
        bank = (4.0, -10.0, 0.0) if env_name == "outdoor_sky" else (0.0, 0.0, 0.0)
        build_airplane_sky_prop(
            name="SkyAirplane",
            loc=(float(p_loc[0]), float(p_loc[1]), float(p_loc[2])),
            banking_deg=bank,
        )
        spawned.append("SkyAirplane")

    elif main_subj in ("neurons", "brain_cells"):
        n_loc = tuple(placements.get(main_subj, {}).get("location", [0.0, 0.0, 1.05]))
        build_neuron_prop(name="NeuronCluster", loc=(float(n_loc[0]), float(n_loc[1]), float(n_loc[2])))
        spawned.append("NeuronCluster")

    narration_low = str(spec.get("narration", "") or spec.get("narration_sentence", "") or "").lower()
    if env_name == "airplane_cabin" and any(k in narration_low for k in ("window", "bleed hole", "hole", "pane")):
        # Move exterior white cloud oval away from middle window so bleed hole stays sharp against blue sky
        ext_cloud = bpy.data.objects.get("ExteriorCloud_1")
        if ext_cloud:
            ext_cloud.location.z = 1.34
            ext_cloud.location.y = 0.28
        # Highlighted triple-pane window ring + crisp circular bleed hole at bottom of WindowSkyPane_1
        root = _make_root("BleedHoleFeature", (0.99, 0.22, 1.02))
        ring_mat = _mat("BleedHoleRing", (0.14, 0.17, 0.22, 1.0), roughness=0.35, metallic=0.7)
        hole_mat = _mat("BleedHoleCore", (0.02, 0.03, 0.05, 1.0), roughness=0.9)
        air_mat = _mat("BleedAirFlow", (0.28, 0.88, 1.0, 1.0), roughness=0.2, emission=(0.25, 0.85, 1.0, 1.0), emission_strength=4.5)

        bpy.ops.mesh.primitive_torus_add(major_radius=0.036, minor_radius=0.008, location=(0.0, 0.0, 0.0))
        ring = bpy.context.active_object
        ring.name = "BleedHole_Grommet"
        ring.rotation_euler = (0.0, math.radians(90.0), 0.0)
        ring.data.materials.append(ring_mat)
        _smooth(ring)
        _parent(ring, root)

        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.028, depth=0.014, location=(0.004, 0.0, 0.0))
        core = bpy.context.active_object
        core.name = "BleedHole_Opening"
        core.rotation_euler = (0.0, math.radians(90.0), 0.0)
        core.data.materials.append(hole_mat)
        _smooth(core)
        _parent(core, root)

        for idx, dx in enumerate((-0.07, -0.04, -0.015)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.010, location=(dx, 0.0, 0.008 * idx))
            dot = bpy.context.active_object
            dot.name = f"BleedAirParticle_{idx}"
            dot.data.materials.append(air_mat)
            _smooth(dot)
            _parent(dot, root)

        spawned.append("BleedHoleFeature")

    return spawned
