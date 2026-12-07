"""Context-Aware 3D Environment Builders for Blender 4.2.3 LTS.

Builds detailed architectural, natural, vehicular, and scientific environments
on demand so scenes visually match narration context cleanly in Cycles.
"""
from __future__ import annotations

import math
from typing import Any

import bpy


def _mat(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.55,
    metallic: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if emission is not None and emission_strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def _box(
    name: str,
    loc: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.data.materials.append(mat)
    return obj


def _cyl(
    name: str,
    loc: tuple[float, float, float],
    radius: float,
    depth: float,
    mat: bpy.types.Material,
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=radius, depth=depth, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    obj.data.materials.append(mat)
    return obj


def _smooth(obj: bpy.types.Object) -> None:
    if obj and obj.type == "MESH" and obj.data:
        for p in obj.data.polygons:
            p.use_smooth = True


def _set_world_bg(
    color_top: tuple[float, float, float, 1.0] | tuple[float, float, float],
    strength: float = 1.0,
) -> None:
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("World")
    world = scene.world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputWorld")
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color_top[:3], 1.0)
    bg.inputs["Strength"].default_value = strength
    links.new(bg.outputs["Background"], out.inputs["Surface"])


def _add_sun(name: str, energy: float, rot_deg: tuple[float, float, float], color=(1.0, 0.97, 0.90)) -> None:
    bpy.ops.object.light_add(type="SUN", location=(0.0, 0.0, 10.0))
    sun = bpy.context.active_object
    sun.name = name
    sun.data.energy = energy
    sun.data.color = color
    sun.rotation_euler = tuple(math.radians(a) for a in rot_deg)


def _add_area(
    name: str,
    loc: tuple[float, float, float],
    energy: float,
    size: float,
    color=(1.0, 1.0, 1.0),
    rot_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> None:
    bpy.ops.object.light_add(type="AREA", location=loc)
    area = bpy.context.active_object
    area.name = name
    area.data.energy = energy
    area.data.size = size
    area.data.color = color
    area.rotation_euler = tuple(math.radians(a) for a in rot_deg)


def build_bedroom() -> dict[str, Any]:
    """Cozy bedroom with bed, mattress, pillow, blanket, nightstand, lamp, and night window."""
    _set_world_bg((0.03, 0.04, 0.08), strength=0.6)

    floor_mat = _mat("BedroomFloorWood", (0.24, 0.14, 0.08, 1.0), roughness=0.45)
    wall_mat = _mat("BedroomWall", (0.14, 0.16, 0.22, 1.0), roughness=0.78)
    wood_mat = _mat("BedWood", (0.18, 0.10, 0.06, 1.0), roughness=0.42)
    mattress_mat = _mat("BedMattress", (0.86, 0.87, 0.90, 1.0), roughness=0.82)
    pillow_mat = _mat("BedPillow", (0.94, 0.94, 0.96, 1.0), roughness=0.85)
    blanket_mat = _mat("BedBlanket", (0.16, 0.30, 0.52, 1.0), roughness=0.88)
    rug_mat = _mat("BedroomRug", (0.28, 0.25, 0.30, 1.0), roughness=0.95)
    lamp_shade = _mat("LampShade", (0.98, 0.84, 0.58, 1.0), roughness=0.5, emission=(1.0, 0.78, 0.42, 1.0), emission_strength=3.5)
    win_glow = _mat("NightWindowGlow", (0.14, 0.28, 0.58, 1.0), roughness=0.2, emission=(0.18, 0.36, 0.72, 1.0), emission_strength=2.2)

    # Room architecture
    _box("BedroomFloor", (0.0, 0.0, -0.025), (5.0, 5.2, 0.05), floor_mat)
    _box("BedroomBackWall", (0.0, 1.35, 1.5), (5.0, 0.12, 3.0), wall_mat)
    _box("BedroomLeftWall", (-2.2, 0.0, 1.5), (0.12, 5.2, 3.0), wall_mat)
    _box("BedroomRug", (0.0, -0.25, 0.006), (2.2, 2.5, 0.012), rug_mat)

    # Window on left wall with cool moonlight pane
    _box("WindowFrame", (-2.12, 0.2, 1.45), (0.08, 1.25, 1.15), wood_mat)
    _box("WindowGlass", (-2.10, 0.2, 1.45), (0.03, 1.10, 1.00), win_glow)

    # Bed centered around x=0, extending y=-0.95 (foot) to y=+1.05 (headboard)
    _box("BedBase", (0.0, 0.05, 0.19), (1.42, 2.02, 0.26), wood_mat)
    _box("BedHeadboard", (0.0, 1.08, 0.62), (1.48, 0.10, 1.12), wood_mat)
    _box("BedMattress", (0.0, 0.04, 0.42), (1.34, 1.94, 0.20), mattress_mat)

    # Rounded pillow at head end (+Y = 0.75)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.78, 0.56))
    pillow = bpy.context.active_object
    pillow.name = "BedPillow"
    pillow.scale = (0.72, 0.42, 0.13)
    mod = pillow.modifiers.new("Bevel", "BEVEL")
    mod.width = 0.05
    mod.segments = 3
    pillow.data.materials.append(pillow_mat)
    _smooth(pillow)

    # Draped blanket covering lower torso & legs (from y=-0.92 up to y=+0.34, leaving chest/shoulders/head clearly visible)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.40, depth=1.24, location=(0.0, -0.29, 0.52))
    blanket = bpy.context.active_object
    blanket.name = "BedBlanket"
    blanket.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    blanket.scale = (1.58, 0.66, 1.0)
    blanket.data.materials.append(blanket_mat)
    _smooth(blanket)

    # Nightstand & glowing warm bedside lamp
    _box("Nightstand", (1.06, 0.78, 0.28), (0.50, 0.46, 0.56), wood_mat)
    _cyl("LampStem", (1.06, 0.78, 0.65), 0.03, 0.20, _mat("Brass", (0.7, 0.58, 0.35, 1.0), 0.3, 0.85))
    _cyl("LampShade", (1.06, 0.78, 0.84), 0.14, 0.22, lamp_shade)

    # Nighttime lighting: warm lamp fill + cool moonlight from window + soft key for clear visibility
    bpy.ops.object.light_add(type="POINT", location=(1.06, 0.78, 0.82))
    lamp_light = bpy.context.active_object
    lamp_light.name = "BedsideLampLight"
    lamp_light.data.energy = 85.0
    lamp_light.data.color = (1.0, 0.76, 0.46)
    lamp_light.data.shadow_soft_size = 0.25

    _add_area("MoonlightWindowLight", (-1.85, 0.20, 1.45), 110.0, 1.2, color=(0.45, 0.68, 1.0), rot_deg=(0.0, 72.0, 0.0))
    _add_area("BedroomTopFill", (0.2, -0.5, 2.55), 55.0, 2.2, color=(0.75, 0.82, 1.0), rot_deg=(12.0, 0.0, 0.0))

    # Hero placed horizontally at foot y=-0.88 rotated -90° around X so head rests on pillow (y~0.75) facing UP
    return {
        "hero_pose": "sleeping_back",
        "hero_loc": (0.0, -0.88, 0.60),
        "hero_rot_deg": (-90.0, 0.0, 0.0),
    }


def build_outdoor_sky() -> dict[str, Any]:
    """Sunlit atmospheric blue sky with volumetric-style fluffy 3D clouds for aerial flight."""
    _set_world_bg((0.18, 0.48, 0.88), strength=1.35)

    cloud_mat = _mat("CloudWhite", (0.98, 0.99, 1.0, 1.0), roughness=0.92)
    horizon_mat = _mat("DistantHorizonHaze", (0.58, 0.76, 0.94, 1.0), roughness=0.95)

    # Vast horizon ground well below flying altitude with no boxy edge or crisp shadow
    _box("DistantTerrainHaze", (0.0, 18.0, -24.0), (240.0, 240.0, 0.2), horizon_mat)

    # Clustered 3D sculpted clouds around flying altitude
    cloud_clusters = [
        ((-4.2, 4.5, 1.2), [(0, 0, 0, 0.9), (0.8, 0.2, -0.1, 0.7), (-0.7, -0.1, -0.1, 0.65)]),
        ((4.5, 6.2, 2.1), [(0, 0, 0, 1.05), (-0.9, 0.1, -0.1, 0.78), (0.85, -0.2, -0.15, 0.72)]),
        ((-1.5, 10.5, 4.4), [(0, 0, 0, 1.2), (1.0, 0.0, -0.15, 0.85), (-0.95, 0.15, -0.1, 0.8)]),
        ((2.8, 2.5, -0.6), [(0, 0, 0, 0.85), (0.7, 0.2, 0.0, 0.6)]),
        ((-3.5, -1.0, 3.8), [(0, 0, 0, 0.75), (0.65, 0.1, -0.05, 0.55)]),
    ]
    for c_idx, (base_loc, puffs) in enumerate(cloud_clusters):
        for p_idx, (dx, dy, dz, rad) in enumerate(puffs):
            bpy.ops.mesh.primitive_uv_sphere_add(
                segments=18,
                ring_count=12,
                radius=rad,
                location=(base_loc[0] + dx, base_loc[1] + dy, base_loc[2] + dz),
            )
            puff = bpy.context.active_object
            puff.name = f"Cloud_{c_idx}_{p_idx}"
            puff.scale = (1.35, 1.1, 0.65)
            puff.data.materials.append(cloud_mat)
            _smooth(puff)

    _add_sun("SkySun", 4.8, (48.0, -25.0, 35.0), color=(1.0, 0.96, 0.88))
    _add_area("SkyBounceFill", (0.0, -4.0, -1.5), 140.0, 4.0, color=(0.72, 0.86, 1.0), rot_deg=(110.0, 0.0, 0.0))

    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_runway_airport() -> dict[str, Any]:
    """Ground airport tarmac with center dashed markings under daylight sky."""
    _set_world_bg((0.28, 0.55, 0.88), strength=1.2)
    tarmac = _mat("RunwayAsphalt", (0.14, 0.15, 0.17, 1.0), roughness=0.82)
    stripe = _mat("RunwayStripe", (0.94, 0.94, 0.92, 1.0), roughness=0.55)
    grass = _mat("AirportGrass", (0.14, 0.28, 0.12, 1.0), roughness=0.92)

    _box("AirportGround", (0.0, 4.0, -0.04), (36.0, 42.0, 0.04), grass)
    _box("RunwayTarmac", (0.0, 4.0, -0.01), (7.5, 42.0, 0.02), tarmac)
    for idx in range(-6, 10):
        _box(f"RunwayDash_{idx}", (0.0, idx * 2.6, 0.005), (0.22, 1.4, 0.01), stripe)
    _box("RunwayEdgeL", (-3.4, 4.0, 0.005), (0.15, 42.0, 0.01), stripe)
    _box("RunwayEdgeR", (3.4, 4.0, 0.005), (0.15, 42.0, 0.01), stripe)

    _add_sun("AirportSun", 4.5, (42.0, 15.0, -35.0))
    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_garage() -> dict[str, Any]:
    """Enclosed garage interior with concrete floor, ribbed garage door, workbench, and overhead light."""
    _set_world_bg((0.06, 0.07, 0.09), strength=0.7)

    concrete = _mat("GarageConcrete", (0.26, 0.27, 0.28, 1.0), roughness=0.78)
    wall = _mat("GarageWall", (0.48, 0.46, 0.42, 1.0), roughness=0.85)
    door_mat = _mat("GarageRollDoor", (0.68, 0.70, 0.73, 1.0), roughness=0.45, metallic=0.35)
    wood = _mat("WorkbenchWood", (0.34, 0.21, 0.11, 1.0), roughness=0.55)
    red_cab = _mat("ToolChestRed", (0.65, 0.08, 0.08, 1.0), roughness=0.35, metallic=0.5)
    light_panel = _mat("CeilingTube", (1.0, 1.0, 0.96, 1.0), roughness=0.2, emission=(1.0, 0.98, 0.92, 1.0), emission_strength=6.0)

    # Floor, back/left/right walls, ceiling
    _box("GarageFloor", (0.0, 0.4, -0.025), (7.0, 8.0, 0.05), concrete)
    _box("GarageBackWall", (0.0, 3.85, 1.75), (7.0, 0.14, 3.5), wall)
    _box("GarageLeftWall", (-3.15, 0.4, 1.75), (0.14, 8.0, 3.5), wall)
    _box("GarageRightWall", (3.15, 0.4, 1.75), (0.14, 8.0, 3.5), wall)
    _box("GarageCeiling", (0.0, 0.4, 3.45), (7.0, 8.0, 0.12), wall)

    # Horizontal panel ribs for the closed roll-up garage door
    for slat in range(6):
        _box(f"GarageDoorPanel_{slat}", (0.0, 3.74, 0.35 + slat * 0.44), (3.8, 0.08, 0.40), door_mat)

    # Workbench + red tool chest along left wall
    _box("GarageWorkbenchTop", (-2.55, 1.35, 0.88), (0.85, 2.2, 0.06), wood)
    _box("GarageWorkbenchBase", (-2.55, 1.35, 0.44), (0.78, 2.0, 0.84), concrete)
    _box("ToolCabinet", (-2.55, -0.35, 0.55), (0.65, 0.85, 1.10), red_cab)

    # Overhead shop lights
    _box("OverheadLightPanel1", (0.0, 0.4, 3.32), (1.8, 0.35, 0.05), light_panel)
    _add_area("GarageKeyLight", (0.0, 0.2, 3.10), 260.0, 2.4, color=(1.0, 0.97, 0.92), rot_deg=(0.0, 0.0, 0.0))
    _add_area("GarageFrontFill", (1.6, -2.5, 1.8), 110.0, 2.2, color=(0.88, 0.93, 1.0), rot_deg=(65.0, 0.0, 28.0))

    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_highway() -> dict[str, Any]:
    """Open multi-lane highway with lane markings, guardrails, street lights, and green verges."""
    _set_world_bg((0.24, 0.52, 0.86), strength=1.25)

    asphalt = _mat("HighwayAsphalt", (0.12, 0.13, 0.14, 1.0), roughness=0.78)
    white_line = _mat("HighwayWhite", (0.92, 0.92, 0.92, 1.0), roughness=0.5)
    yellow_line = _mat("HighwayYellow", (0.94, 0.72, 0.12, 1.0), roughness=0.5)
    metal = _mat("GuardrailSteel", (0.55, 0.58, 0.62, 1.0), roughness=0.35, metallic=0.8)
    grass = _mat("HighwayGrass", (0.15, 0.30, 0.12, 1.0), roughness=0.92)
    lamp_glow = _mat("StreetLampGlow", (1.0, 0.9, 0.7, 1.0), roughness=0.2, emission=(1.0, 0.88, 0.65, 1.0), emission_strength=4.5)

    # Roadway + grass shoulders
    _box("HighwayVerge", (0.0, 8.0, -0.05), (42.0, 64.0, 0.04), grass)
    _box("HighwayRoad", (0.0, 8.0, -0.015), (7.6, 64.0, 0.03), asphalt)

    # Edge lines + central dashed yellow divider
    _box("ShoulderLineL", (-3.3, 8.0, 0.004), (0.14, 64.0, 0.008), white_line)
    _box("ShoulderLineR", (3.3, 8.0, 0.004), (0.14, 64.0, 0.008), white_line)
    for d in range(-6, 15):
        _box(f"CenterDash_{d}", (-0.08, d * 2.8, 0.005), (0.12, 1.35, 0.008), yellow_line)

    # Steel guardrails + light poles on sides
    _box("GuardrailL", (-3.85, 8.0, 0.52), (0.08, 60.0, 0.24), metal)
    _box("GuardrailR", (3.85, 8.0, 0.52), (0.08, 60.0, 0.24), metal)
    for p_idx in range(-2, 6):
        y_pos = p_idx * 7.0
        _box(f"PostL_{p_idx}", (-3.85, y_pos, 0.30), (0.10, 0.10, 0.60), metal)
        _box(f"PostR_{p_idx}", (3.85, y_pos, 0.30), (0.10, 0.10, 0.60), metal)
        if p_idx % 2 == 0:
            _cyl(f"StreetPoleR_{p_idx}", (4.25, y_pos, 2.2), 0.07, 4.4, metal)
            _box(f"StreetArmR_{p_idx}", (3.55, y_pos, 4.35), (1.4, 0.12, 0.10), metal)
            _box(f"StreetBulbR_{p_idx}", (2.95, y_pos, 4.28), (0.35, 0.18, 0.06), lamp_glow)

    _add_sun("HighwaySun", 4.6, (44.0, -28.0, 32.0))
    _add_area("HighwaySkyFill", (0.0, -3.5, 4.5), 110.0, 5.0, color=(0.75, 0.88, 1.0), rot_deg=(35.0, 0.0, 0.0))

    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_city_street() -> dict[str, Any]:
    """Urban street with sidewalks, buildings, and street lamps."""
    info = build_highway()
    bldg_mat = _mat("CityBuildingConcrete", (0.28, 0.30, 0.35, 1.0), roughness=0.75)
    win_mat = _mat("BuildingWindowLit", (0.95, 0.88, 0.68, 1.0), roughness=0.3, emission=(0.95, 0.85, 0.60, 1.0), emission_strength=1.2)
    _box("SidewalkL", (-5.2, 8.0, 0.06), (2.6, 56.0, 0.12), _mat("Sidewalk", (0.52, 0.52, 0.52, 1.0), 0.85))
    _box("SidewalkR", (5.2, 8.0, 0.06), (2.6, 56.0, 0.12), _mat("SidewalkR", (0.52, 0.52, 0.52, 1.0), 0.85))
    for i in range(-1, 5):
        y = i * 6.5
        _box(f"BldgL_{i}", (-8.5, y, 4.5), (4.5, 5.2, 9.0), bldg_mat)
        _box(f"BldgR_{i}", (8.5, y, 5.2), (4.5, 5.2, 10.4), bldg_mat)
        _box(f"WinStripL_{i}", (-6.22, y, 4.5), (0.08, 3.6, 5.8), win_mat)
        _box(f"WinStripR_{i}", (6.22, y, 5.0), (0.08, 3.6, 6.4), win_mat)
    return info


def build_car_interior() -> dict[str, Any]:
    """Vehicle interior cockpit with dashboard, steering wheel, and driver seat."""
    _set_world_bg((0.18, 0.38, 0.66), strength=0.9)
    dash = _mat("CarDash", (0.09, 0.10, 0.12, 1.0), roughness=0.6)
    seat = _mat("CarSeat", (0.16, 0.17, 0.20, 1.0), roughness=0.8)
    _box("CarFloor", (0.0, 0.3, 0.0), (1.6, 2.2, 0.05), dash)
    _box("Dashboard", (0.0, 0.85, 0.95), (1.5, 0.45, 0.55), dash)
    _box("DriverSeatBase", (-0.32, 0.15, 0.38), (0.48, 0.52, 0.14), seat)
    _box("DriverSeatBack", (-0.32, -0.08, 0.72), (0.48, 0.14, 0.65), seat)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.17, minor_radius=0.022, location=(-0.32, 0.58, 0.95))
    wheel = bpy.context.active_object
    wheel.name = "SteeringWheel"
    wheel.rotation_euler = (math.radians(68.0), 0.0, 0.0)
    wheel.data.materials.append(dash)
    _smooth(wheel)
    _add_area("CabinDayFill", (0.0, 1.2, 1.5), 95.0, 1.8, color=(0.90, 0.96, 1.0), rot_deg=(70.0, 0.0, 0.0))
    return {"hero_pose": "driving", "hero_loc": (-0.32, 0.15, 0.35)}


def build_anatomical_brain() -> dict[str, Any]:
    """Clean clinical presentation space highlighting character + 3D human brain."""
    _set_world_bg((0.05, 0.08, 0.14), strength=0.85)
    stage = _mat("ClinicalStage", (0.10, 0.13, 0.19, 1.0), roughness=0.55)
    backdrop = _mat("MedicalBackdrop", (0.06, 0.11, 0.18, 1.0), roughness=0.8)
    plinth = _mat("BrainPedestal", (0.16, 0.22, 0.32, 1.0), roughness=0.35, metallic=0.25)

    _box("ClinicalFloor", (0.0, 0.0, -0.02), (8.0, 8.0, 0.04), stage)
    _box("MedicalBackWall", (0.0, 2.8, 2.0), (8.0, 0.15, 4.5), backdrop)
    _cyl("BrainPedestal", (0.36, 0.0, 0.42), 0.28, 0.84, plinth)

    _add_area("ClinicalKey", (-1.5, -2.5, 2.4), 165.0, 2.0, color=(1.0, 0.98, 0.95), rot_deg=(58.0, 0.0, -32.0))
    _add_area("ClinicalRim", (1.6, 1.8, 2.2), 130.0, 1.6, color=(0.35, 0.72, 1.0), rot_deg=(58.0, 0.0, 145.0))
    _add_area("PresenterFill", (-0.5, -2.2, 1.6), 95.0, 1.8, color=(0.92, 0.95, 1.0), rot_deg=(72.0, 0.0, 0.0))

    return {
        "hero_pose": "pointing",
        "hero_loc": (-0.36, 0.0, 0.0),
        "hero_rot_deg": (0.0, 0.0, -20.0),
    }


def build_microscopic_neural() -> dict[str, Any]:
    """Deep microscopic bioluminescent neural world isolating neurons & synapses."""
    _set_world_bg((0.015, 0.055, 0.095), strength=0.95)
    bokeh = _mat("NeuralAmbientNode", (0.12, 0.55, 0.82, 1.0), roughness=0.3, emission=(0.18, 0.68, 0.95, 1.0), emission_strength=1.8)
    for idx, loc in enumerate([(-2.2, 2.8, 1.8), (2.4, 3.2, 0.4), (-1.4, 3.8, -0.2), (1.8, 2.2, 2.2)]):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.09, location=loc)
        s = bpy.context.active_object
        s.name = f"NeuralBokeh_{idx}"
        s.data.materials.append(bokeh)
        _smooth(s)
    _add_area("MicroKey", (-1.8, -2.5, 2.2), 140.0, 1.8, color=(0.6, 0.88, 1.0), rot_deg=(60.0, 0.0, -35.0))
    _add_area("MicroRim", (2.0, 1.8, 1.5), 110.0, 1.4, color=(0.3, 0.95, 0.85), rot_deg=(65.0, 0.0, 140.0))
    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_ocean_underwater() -> dict[str, Any]:
    """Deep underwater environment with sandy seabed, water backdrop, and caustic shafts."""
    _set_world_bg((0.02, 0.14, 0.28), strength=1.1)
    sand = _mat("SeafloorSand", (0.36, 0.34, 0.26, 1.0), roughness=0.92)
    _box("OceanSeabed", (0.0, 2.0, -0.2), (24.0, 24.0, 0.2), sand)
    _add_area("UnderwaterCausticTop", (0.0, 0.0, 6.0), 220.0, 4.5, color=(0.35, 0.78, 0.98), rot_deg=(0.0, 0.0, 0.0))
    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


def build_ocean_surface() -> dict[str, Any]:
    """Open sea water surface under bright maritime sky."""
    _set_world_bg((0.25, 0.56, 0.88), strength=1.25)
    water = _mat("OceanWater", (0.04, 0.22, 0.38, 1.0), roughness=0.14, metallic=0.15)
    _box("OceanSurfacePlane", (0.0, 8.0, 0.0), (50.0, 50.0, 0.05), water)
    _add_sun("MaritimeSun", 4.5, (45.0, -25.0, 30.0))
    return {"hero_pose": "none", "hero_loc": (0.0, 0.0, 0.0)}


CONTEXT_ENV_BUILDERS = {
    "bedroom": build_bedroom,
    "outdoor_sky": build_outdoor_sky,
    "runway_airport": build_runway_airport,
    "garage": build_garage,
    "highway": build_highway,
    "city_street": build_city_street,
    "car_interior": build_car_interior,
    "anatomical_brain": build_anatomical_brain,
    "microscopic_neural": build_microscopic_neural,
    "ocean_underwater": build_ocean_underwater,
    "ocean_surface": build_ocean_surface,
}
