"""Builds the Eclipse Egg and Eclipse Requiem Dragon, renders concept shots, exports FBX.

Usage: blender -b --python tools/blender/build_assets.py -- <repo_root> [--no-render]
Conventions: Z up, pets face -Y (Blender front view), 1 Blender unit = 1 stud.
Each Roblox part is a separate object so materials map 1:1 to MeshParts
(Neon for emissive parts, no textures needed).
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["."]
ROOT = os.path.abspath(args[0])
RENDER = "--no-render" not in args
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(os.path.join(ASSETS, "renders"), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


# ---------- materials ----------
def mat(name, color, emit=0.0, metal=0.0, rough=0.5):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*color, 1)
    return m


M = {
    "obsidian": mat("Obsidian", (0.025, 0.02, 0.035), rough=0.3),
    "gold": mat("Gold", (1.0, 0.62, 0.12), metal=1.0, rough=0.22),
    "membrane": mat("Membrane", (0.09, 0.015, 0.11), rough=0.6),
    "eye": mat("EyeGlow", (1.0, 0.5, 0.04), emit=12),
    "corona": mat("Corona", (1.0, 0.68, 0.18), emit=7),
    "crack": mat("CrackGlow", (1.0, 0.42, 0.04), emit=14),
    "bone": mat("Bone", (0.92, 0.86, 0.74), rough=0.4),
    "void": mat("Void", (0.0, 0.0, 0.0), rough=1.0),
}


# ---------- helpers ----------
def link(ob):
    scene.collection.objects.link(ob)
    return ob


def activate(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def apply_all(ob):
    activate(ob)
    for md in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)


def set_mat(ob, m):
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return ob


def skin(name, verts, edges, radii, m, subdiv=2):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, [])
    ob = link(bpy.data.objects.new(name, me))
    activate(ob)
    bpy.ops.object.modifier_add(type="SKIN")
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = r if isinstance(r, tuple) else (r, r)
    sv[0].use_root = True
    sd = ob.modifiers.new("Sub", "SUBSURF")
    sd.levels = sd.render_levels = subdiv
    apply_all(ob)
    bpy.ops.object.shade_smooth()
    return set_mat(ob, m)


def mirror_x(ob):
    md = ob.modifiers.new("Mirror", "MIRROR")
    md.use_axis[0] = True
    apply_all(ob)
    return ob


def cone(name, loc, rot, r1, depth, m, verts=8):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=0, depth=depth,
                                    location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    bpy.ops.object.shade_flat()
    return set_mat(ob, m)


def join(name, obs):
    activate(obs[0])
    for o in obs[1:]:
        o.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    ob.data.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return ob


def tube_from_points(name, pts, bevel, m, cyclic=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel
    cu.bevel_resolution = 1
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    sp.use_cyclic_u = cyclic
    ob = link(bpy.data.objects.new(name, cu))
    activate(ob)
    bpy.ops.object.convert(target="MESH")
    return set_mat(bpy.context.active_object, m)


# ---------- dragon ----------
def build_dragon():
    # Spine + legs (left side only for legs; mirrored after).
    v = [
        (0, 0.5, 0.9), (0, 0.0, 1.0), (0, -0.4, 1.15),           # 0 hips, 1 belly, 2 chest
        (0, -0.62, 1.55), (0, -0.74, 1.95), (0, -0.85, 2.25),    # 3,4 neck, 5 head
        (0, -1.3, 2.17), (0, -1.58, 2.08),                       # 6,7 snout
        (0, 1.0, 0.8), (0, 1.5, 0.6), (0, 2.0, 0.55), (0, 2.45, 0.8),  # 8-11 tail
        (0.42, 0.55, 0.62), (0.46, 0.42, 0.12),                  # 12,13 back leg L
        (0.38, -0.42, 0.62), (0.4, -0.52, 0.12),                 # 14,15 front leg L
        (-0.42, 0.55, 0.62), (-0.46, 0.42, 0.12),
        (-0.38, -0.42, 0.62), (-0.4, -0.52, 0.12),
    ]
    e = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7),
         (0, 8), (8, 9), (9, 10), (10, 11),
         (0, 12), (12, 13), (2, 14), (14, 15), (0, 16), (16, 17), (2, 18), (18, 19)]
    r = [0.46, 0.52, 0.5, 0.3, 0.27, (0.44, 0.42), (0.27, 0.24), (0.19, 0.15),
         0.32, 0.22, 0.13, 0.05, 0.25, 0.2, 0.2, 0.17, 0.25, 0.2, 0.2, 0.17]
    body = skin("DragonBody", v, e, r, M["obsidian"])

    # Gold belly plates: downward-facing faces on the torso/neck underside.
    body.data.materials.append(M["gold"])
    for p in body.data.polygons:
        c = p.center
        if p.normal.z < -0.45 and -0.9 < c.y < 1.0 and c.z > 0.55 and abs(c.x) < 0.42:
            p.material_index = 1
        if p.normal.y < -0.55 and -0.75 < c.y < -0.3 and 1.1 < c.z < 2.0:  # throat
            p.material_index = 1

    horns = []
    for sx in (1, -1):
        horns.append(skin("Horn", [(0.2 * sx, -0.78, 2.5), (0.32 * sx, -0.58, 2.78),
                                   (0.4 * sx, -0.28, 2.92), (0.42 * sx, 0.02, 2.86)],
                          [(0, 1), (1, 2), (2, 3)], [0.1, 0.08, 0.05, 0.01], M["gold"], 1))
        horns.append(skin("HornSmall", [(0.32 * sx, -0.72, 2.3), (0.5 * sx, -0.52, 2.42),
                                        (0.6 * sx, -0.3, 2.42)],
                          [(0, 1), (1, 2)], [0.07, 0.05, 0.01], M["gold"], 1))

    spikes = []
    for i, (y, z, s) in enumerate([(-0.55, 1.84, 0.7), (-0.35, 1.62, 0.85), (-0.08, 1.52, 1.0),
                                   (0.22, 1.46, 1.0), (0.52, 1.36, 0.9), (0.88, 1.13, 0.75),
                                   (1.28, 0.92, 0.6), (1.72, 0.78, 0.45), (2.12, 0.76, 0.35)]):
        spikes.append(cone(f"Spike{i}", (0, y, z), (-0.5, 0, 0), 0.11 * s, 0.38 * s, M["gold"], 4))

    eyes = []
    for sx in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.085,
                                             location=(0.21 * sx, -1.13, 2.33))
        ob = bpy.context.active_object
        ob.scale = (1.0, 0.6, 0.55)  # narrow, angry slit
        ob.rotation_euler = (0, 0.35 * sx, 0)
        bpy.ops.object.shade_smooth()
        eyes.append(set_mat(ob, M["eye"]))

    teeth = []
    for sx in (1, -1):
        for y in (-1.5, -1.32):
            teeth.append(cone("Tooth", (0.11 * sx, y, 1.98), (math.pi, 0, 0), 0.035, 0.14, M["bone"], 6))

    # Wings: membrane n-gon + bony arm/finger skeleton, left side then mirrored.
    wp = [(0.3, 0.1, 1.42), (0.36, -0.28, 1.48), (1.0, -0.22, 2.1), (1.95, 0.0, 2.65),
          (1.55, 0.38, 1.95), (1.85, 0.72, 1.6), (1.25, 0.7, 1.35), (1.1, 1.02, 0.98),
          (0.36, 0.5, 1.25)]
    me = bpy.data.meshes.new("Membrane")
    me.from_pydata(wp, [], [list(range(len(wp)))])
    mem = link(bpy.data.objects.new("Membrane", me))
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    so = mem.modifiers.new("Solid", "SOLIDIFY"); so.thickness = 0.04
    apply_all(mem)
    set_mat(mem, M["membrane"])
    mirror_x(mem)

    arm = skin("WingArm", [(0.36, -0.2, 1.46), (1.0, -0.22, 2.1), (1.95, 0.0, 2.65),
                           (1.85, 0.72, 1.6), (1.1, 1.02, 0.98)],
               [(0, 1), (1, 2), (1, 3), (1, 4)], [0.09, 0.075, 0.015, 0.012, 0.012], M["obsidian"], 1)
    mirror_x(arm)
    claws = [cone("WingClaw", (1.0 * sx, -0.32, 2.2), (0.6, 0, 0), 0.05, 0.18, M["gold"], 6) for sx in (1, -1)]

    # Eclipse halo: black sun disc with a burning corona ring and rays.
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.7, depth=0.03,
                                        location=(0, -0.45, 2.55), rotation=(math.pi / 2, 0, 0))
    disc = set_mat(bpy.context.active_object, M["void"]); disc.name = "HaloDisc"
    bpy.ops.mesh.primitive_torus_add(major_radius=0.74, minor_radius=0.045, major_segments=48,
                                     minor_segments=8, location=(0, -0.47, 2.55),
                                     rotation=(math.pi / 2, 0, 0))
    ring = set_mat(bpy.context.active_object, M["corona"])
    rays = []
    for i in range(16):
        a = i / 16 * math.tau
        L = 0.32 if i % 2 == 0 else 0.18
        d = 0.78 + L / 2
        rays.append(cone("Ray", (math.cos(a) * d, -0.47, 2.55 + math.sin(a) * d),
                         (0, -(a - math.pi / 2), 0), 0.05, L, M["corona"], 4))
    for rr in rays:  # cones point +Z; spin them in the XZ plane to point outward
        rr.rotation_euler = (0, math.pi / 2 - math.atan2(rr.location.z - 2.55, rr.location.x), 0)

    body_gold = body  # belly faces split off at export time
    parts = {
        "Body": join("Body", [body_gold, arm]),
        "Gold": join("Gold", horns + spikes + claws),
        "Wings": mem,
        "Eyes": join("Eyes", eyes),
        "Teeth": join("Teeth", teeth),
        "HaloDisc": disc,
        "HaloRing": join("HaloRing", [ring] + rays),
    }
    # Split body by material so the belly becomes its own gold MeshPart.
    activate(parts["Body"])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in bpy.context.selected_objects:
        if o.active_material == M["gold"] and o is not parts["Body"]:
            o.name = "Belly"; parts["Belly"] = o
        elif o.active_material == M["gold"]:
            o.name = "Belly"; parts["Belly"] = o
    for o in bpy.context.selected_objects:
        if o.active_material == M["obsidian"]:
            o.name = "Body"; parts["Body"] = o
    for name, o in parts.items():
        o.name = "Dragon_" + name
    return list(parts.values())


# ---------- egg ----------
EGG_H = 1.3


def egg_radius(z):  # z relative to egg centre, in [-EGG_H, EGG_H]
    t = max(-1.0, min(1.0, z / EGG_H))
    base = math.sqrt(max(0.0, 1 - t * t))
    return base * (1 - 0.18 * max(0.0, t))


def build_egg():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=1.0, location=(0, 0, 0))
    shell = bpy.context.active_object
    for vtx in shell.data.vertices:
        z = vtx.co.z * EGG_H
        k = 1 - 0.18 * max(0.0, vtx.co.z)
        vtx.co = Vector((vtx.co.x * k, vtx.co.y * k, z + EGG_H))
    bpy.ops.object.shade_smooth()
    set_mat(shell, M["obsidian"])

    # Glowing fracture ring around the egg, plus branches climbing upward.
    cracks = []
    pts = []
    n = 26
    for i in range(n):
        a = i / n * math.tau
        z = 0.1 * (1 if i % 2 else -1) + 0.04 * math.sin(i * 2.3)
        rad = egg_radius(z) + 0.01
        pts.append((math.cos(a) * rad, math.sin(a) * rad, z + EGG_H))
    cracks.append(tube_from_points("CrackRing", pts, 0.035, M["crack"], cyclic=True))
    for k in range(5):
        a0 = k / 5 * math.tau + 0.3
        branch = []
        for j in range(5):
            z = 0.1 + j * 0.2
            a = a0 + (0.09 if j % 2 else -0.09)
            rad = egg_radius(z) + 0.01
            branch.append((math.cos(a) * rad, math.sin(a) * rad, z + EGG_H))
        cracks.append(tube_from_points("CrackBranch", branch, 0.022, M["crack"]))

    # Eclipse emblem on the front.
    z = 0.55
    rad = egg_radius(z)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.26, minor_radius=0.035, major_segments=32,
                                     minor_segments=6, location=(0, -rad - 0.01, z + EGG_H),
                                     rotation=(math.pi / 2 - 0.25, 0, 0))
    emblem = set_mat(bpy.context.active_object, M["gold"])

    # Gold claws gripping the base.
    claws = []
    for i in range(5):
        a = i / 5 * math.tau + math.pi / 2
        claws.append(skin("EggClaw", [(math.cos(a) * 0.95, math.sin(a) * 0.95, 0.05),
                                      (math.cos(a) * 1.02, math.sin(a) * 1.02, 0.4),
                                      (math.cos(a) * 0.82, math.sin(a) * 0.82, 0.8)],
                          [(0, 1), (1, 2)], [0.13, 0.08, 0.01], M["gold"], 1))

    return [
        join("Egg_Shell", [shell]),
        join("Egg_Cracks", cracks),
        join("Egg_Gold", [emblem] + claws),
    ]


dragon = build_dragon()
egg = build_egg()


def tris(obs):
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in obs)


print(f"TRIS dragon={tris(dragon)} egg={tris(egg)}")
for o in dragon + egg:
    print(f"  {o.name}: {tris([o])} tris, material={o.active_material.name}")


# ---------- export ----------
def export(obs, path):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in obs:
        o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"},
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE")


export(dragon, os.path.join(ASSETS, "EclipseRequiemDragon.fbx"))
export(egg, os.path.join(ASSETS, "EclipseEgg.fbx"))


# ---------- concept renders ----------
def render_setup():
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    world = bpy.data.worlds.new("W"); scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.006, 0.004, 0.012, 1)

    bpy.ops.mesh.primitive_plane_add(size=40)
    floor = bpy.context.active_object
    set_mat(floor, mat("Floor", (0.02, 0.015, 0.025), rough=0.25))

    def area(loc, energy, color, size):
        ld = bpy.data.lights.new("L", "AREA"); ld.energy = energy; ld.color = color; ld.size = size
        lo = link(bpy.data.objects.new("L", ld)); lo.location = loc
        c = lo.constraints.new("TRACK_TO"); c.target = target
        return lo

    global target
    target = link(bpy.data.objects.new("Target", None))
    area((-4, -5, 6), 900, (1.0, 0.85, 0.7), 4)     # warm key
    area((4, 4, 4), 1400, (1.0, 0.45, 0.1), 3)       # burning rim
    area((5, -3, 1.5), 250, (0.45, 0.25, 1.0), 3)    # purple fill

    cd = bpy.data.cameras.new("Cam"); cd.lens = 50
    cam = link(bpy.data.objects.new("Cam", cd)); scene.camera = cam
    c = cam.constraints.new("TRACK_TO"); c.target = target
    return cam


def shot(cam, obs_visible, cam_loc, tgt, name):
    for o in dragon + egg:
        o.hide_render = o not in obs_visible
    cam.location = cam_loc
    target.location = tgt
    scene.render.filepath = os.path.join(ASSETS, "renders", name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


if RENDER:
    cam = render_setup()
    shot(cam, dragon, (-4.2, -6.8, 3.4), (0, -0.1, 1.45), "dragon_front.png")
    shot(cam, dragon, (6.5, 3.2, 3.6), (0, 0.3, 1.4), "dragon_back.png")
    shot(cam, egg, (-2.2, -5.2, 2.6), (0, 0, 1.25), "egg.png")
    for o in egg:  # lineup: egg beside the dragon
        o.location.x += 3.2; o.location.y += 0.6
    shot(cam, dragon + egg, (-2.8, -10.5, 3.8), (1.5, 0, 1.35), "lineup.png")
    for o in egg:
        o.location.x -= 3.2; o.location.y -= 0.6

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ASSETS, "EclipseAssets.blend"))
print("DONE")
