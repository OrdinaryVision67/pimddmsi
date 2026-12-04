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
    "obsidian": mat("Obsidian", (0.03, 0.022, 0.045), rough=0.45),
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
    """Cone whose tip points along +Z before `rot` is applied."""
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
HALO_C = Vector((0, 0.55, 2.95))  # eclipse halo centre, behind the horns


def build_dragon():
    # Crouched predator: barrel chest, low forward head. Legs listed left then right.
    v = [
        (0, 0.45, 0.95), (0, 0.0, 1.05), (0, -0.42, 1.22),        # 0 hips, 1 belly, 2 chest
        (0, -0.72, 1.58), (0, -0.88, 1.9),                         # 3,4 neck
        (0, -1.02, 2.1), (0, -1.38, 2.08), (0, -1.72, 2.0),        # 5,6,7 skull -> snout
        (0, 0.95, 0.85), (0, 1.5, 0.66), (0, 2.05, 0.62), (0, 2.55, 0.82), (0, 2.85, 1.12),  # 8-12 tail
        (0.44, 0.52, 0.6), (0.5, 0.36, 0.12),                      # 13,14 back leg L
        (0.42, -0.5, 0.7), (0.47, -0.64, 0.12),                    # 15,16 front leg L
        (-0.44, 0.52, 0.6), (-0.5, 0.36, 0.12),
        (-0.42, -0.5, 0.7), (-0.47, -0.64, 0.12),
    ]
    e = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7),
         (0, 8), (8, 9), (9, 10), (10, 11), (11, 12),
         (0, 13), (13, 14), (2, 15), (15, 16), (0, 17), (17, 18), (2, 19), (19, 20)]
    r = [0.4, 0.45, 0.5, 0.32, 0.27, (0.48, 0.4), (0.4, 0.27), (0.28, 0.17),
         0.3, 0.22, 0.14, 0.08, 0.04,
         0.24, 0.19, 0.21, 0.17, 0.24, 0.19, 0.21, 0.17]
    body = skin("DragonBody", v, e, r, M["obsidian"])
    # Lower jaw hangs wide open so the throat fire is visible from the front.
    jaw = skin("Jaw", [(0, -1.02, 1.92), (0, -1.34, 1.62), (0, -1.6, 1.48)],
               [(0, 1), (1, 2)], [0.22, 0.15, 0.09], M["obsidian"])

    gold = []
    for sx in (1, -1):
        gold.append(skin("Horn", [(0.2 * sx, -0.98, 2.36), (0.36 * sx, -0.76, 2.7), (0.42 * sx, -0.42, 2.94),
                                  (0.38 * sx, -0.06, 3.02), (0.3 * sx, 0.18, 2.92)],
                         [(0, 1), (1, 2), (2, 3), (3, 4)], [0.11, 0.09, 0.065, 0.035, 0.005], M["gold"], 1))
        gold.append(skin("HornSide", [(0.36 * sx, -0.95, 2.18), (0.62 * sx, -0.78, 2.3), (0.78 * sx, -0.55, 2.28)],
                         [(0, 1), (1, 2)], [0.07, 0.045, 0.005], M["gold"], 1))
        # Brow ridge over each eye gives the angry glare.
        gold.append(cone("Brow", (0.22 * sx, -1.3, 2.31), (-1.75, 0, 0.35 * sx), 0.06, 0.34, M["gold"], 4))
    for i, (y, z, s) in enumerate([(-0.58, 1.86, 0.7), (-0.36, 1.66, 0.9), (-0.08, 1.56, 1.05),
                                   (0.22, 1.48, 1.0), (0.52, 1.37, 0.85), (0.9, 1.15, 0.75),
                                   (1.32, 0.95, 0.6), (1.78, 0.84, 0.45), (2.22, 0.86, 0.35)]):
        gold.append(cone(f"Spike{i}", (0, y, z), (-0.5, 0, 0), 0.11 * s, 0.4 * s, M["gold"], 4))
    gold.append(cone("TailBlade", (0, 2.98, 1.32), (-0.55, 0, 0), 0.16, 0.6, M["gold"], 4))

    bone = []
    for sx in (1, -1):
        for y in (-1.66, -1.5, -1.34):
            bone.append(cone("Fang", (0.13 * sx, y, 1.9), (math.pi, 0, 0), 0.04,
                             0.2 if y > -1.6 else 0.14, M["bone"], 6))
        for y, z in ((-1.52, 1.62), (-1.34, 1.74)):
            bone.append(cone("LowFang", (0.1 * sx, y, z), (0, 0, 0), 0.035, 0.16, M["bone"], 6))
        for (fx, fy) in ((0.5, 0.36), (0.47, -0.64)):
            for dx in (-0.1, 0, 0.1):
                bone.append(cone("Claw", ((fx + dx) * sx, fy - 0.2, 0.06), (math.pi / 2 + 0.2, 0, 0),
                                 0.045, 0.18, M["bone"], 6))

    eyes = []
    for sx in (1, -1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.1,
                                             location=(0.25 * sx, -1.36, 2.22))
        ob = bpy.context.active_object
        ob.scale = (1.5, 0.6, 0.42)  # slit, long across the face
        ob.rotation_euler = (0, -0.45 * sx, -0.5 * sx)  # inner corner low = angry slant
        bpy.ops.object.shade_smooth()
        eyes.append(set_mat(ob, M["eye"]))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.16, location=(0, -1.38, 1.8))
    throat = set_mat(bpy.context.active_object, M["crack"])  # fire glowing inside the open jaw
    throat.scale = (0.8, 1.5, 0.75)

    # Wings: scalloped membrane n-gon + bony arm/fingers, left side then mirrored.
    root_f, elbow, tip = (0.32, -0.35, 1.5), (1.15, -0.25, 2.4), (2.35, 0.15, 3.05)
    f1, f2, f3, root_b = (2.45, 0.75, 2.1), (2.05, 1.2, 1.45), (1.35, 1.4, 1.0), (0.35, 0.45, 1.3)
    wp = [root_f, elbow, tip, f1, (1.85, 0.7, 2.0), f2, (1.5, 1.0, 1.5), f3, root_b]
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
    arm = skin("WingArm", [root_f, elbow, tip, f1, f2, f3],
               [(0, 1), (1, 2), (1, 3), (1, 4), (1, 5)],
               [0.1, 0.085, 0.015, 0.012, 0.012, 0.012], M["obsidian"], 1)
    mirror_x(arm)
    for sx in (1, -1):
        gold.append(cone("WingClaw", (1.15 * sx, -0.36, 2.52), (0.6, 0, 0), 0.06, 0.24, M["gold"], 6))

    # Eclipse halo: black sun disc + burning corona ring and rays, in the XZ plane.
    c = HALO_C
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.86, depth=0.03, location=c,
                                        rotation=(math.pi / 2, 0, 0))
    disc = set_mat(bpy.context.active_object, M["void"])
    bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.05, major_segments=48,
                                     minor_segments=8, location=c - Vector((0, 0.02, 0)),
                                     rotation=(math.pi / 2, 0, 0))
    halo = [set_mat(bpy.context.active_object, M["corona"])]
    for i in range(16):
        a = i / 16 * math.tau
        L = 0.42 if i % 2 == 0 else 0.22
        d = 0.95 + L / 2
        # Y-rotation by (pi/2 - a) turns the +Z tip toward (cos a, 0, sin a).
        halo.append(cone("Ray", (c.x + math.cos(a) * d, c.y - 0.02, c.z + math.sin(a) * d),
                         (0, math.pi / 2 - a, 0), 0.055, L, M["corona"], 4))

    parts = {
        "Body": join("Body", [body, jaw, arm]),
        "Gold": join("Gold", gold),
        "Wings": mem,
        "Eyes": join("Eyes", eyes + [throat]),
        "Teeth": join("Teeth", bone),
        "HaloDisc": disc,
        "HaloRing": join("HaloRing", halo),
    }
    # Skin+subsurf is dense; collapse to a follower-pet budget without visible faceting.
    dec = parts["Body"].modifiers.new("Dec", "DECIMATE")
    dec.ratio = 0.4
    apply_all(parts["Body"])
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


# ---------- Luau mesh modules (built at runtime with EditableMesh) ----------
def export_luau(obs, prefix, path):
    """Packs each object as base64 binary: per vertex 3x f32 position (relative to the part
    centre) + 3x i8 normal + 1 pad byte, then u16 triangle indices. Axes are converted to
    Roblox (x, y, z) = (-bx, bz, by): a proper rotation, so CCW winding is preserved."""
    import base64, struct
    out = ["-- Generated by tools/blender/build_assets.py. Do not edit by hand.",
           "-- Data: base64 of [f32 px,py,pz, i8 nx,ny,nz, pad] * VertexCount .. [u16 a,b,c] * TriangleCount",
           "return {"]
    for ob in obs:
        me = ob.data
        me.calc_loop_triangles()
        cn = me.corner_normals
        key_to_id, verts, normals, tris_out = {}, [], [], []
        for lt in me.loop_triangles:
            ids = []
            for li in lt.loops:
                vi = me.loops[li].vertex_index
                co = me.vertices[vi].co
                n = cn[li].vector
                rn = (round(-n.x * 127), round(n.z * 127), round(n.y * 127))
                key = (vi, rn)
                if key not in key_to_id:
                    key_to_id[key] = len(verts)
                    verts.append((-co.x, co.z, co.y))
                    normals.append(rn)
                ids.append(key_to_id[key])
            tris_out.append(ids)
        assert len(verts) < 65535, ob.name
        lo = [min(v[i] for v in verts) for i in range(3)]
        hi = [max(v[i] for v in verts) for i in range(3)]
        c = [(lo[i] + hi[i]) / 2 for i in range(3)]
        blob = bytearray()
        for v, n in zip(verts, normals):
            blob += struct.pack("<fffbbbx", v[0] - c[0], v[1] - c[1], v[2] - c[2], *n)
        for t in tris_out:
            blob += struct.pack("<HHH", *t)
        name = ob.name[len(prefix):]
        out.append(f'\t{{ Name = "{name}", Material = "{ob.active_material.name}", '
                   f"Center = {{ {c[0]:.4f}, {c[1]:.4f}, {c[2]:.4f} }}, "
                   f"Size = {{ {hi[0] - lo[0]:.4f}, {hi[1] - lo[1]:.4f}, {hi[2] - lo[2]:.4f} }}, "
                   f"VertexCount = {len(verts)}, TriangleCount = {len(tris_out)},\n"
                   f'\t\tData = "{base64.b64encode(bytes(blob)).decode()}" }},')
        print(f"  luau {ob.name}: {len(verts)} verts, {len(tris_out)} tris, {len(blob)} bytes")
    out.append("}")
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


MESH_DIR = os.path.join(ROOT, "src", "shared", "Meshes")
os.makedirs(MESH_DIR, exist_ok=True)
export_luau(dragon, "Dragon_", os.path.join(MESH_DIR, "EclipseRequiemDragon.luau"))
export_luau(egg, "Egg_", os.path.join(MESH_DIR, "EclipseEgg.luau"))


# ---------- concept renders ----------
target = None


def render_setup():
    global target
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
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
    set_mat(bpy.context.active_object, mat("Floor", (0.02, 0.015, 0.025), rough=0.25))
    target = link(bpy.data.objects.new("Target", None))

    def area(loc, energy, color, size):
        ld = bpy.data.lights.new("L", "AREA"); ld.energy = energy; ld.color = color; ld.size = size
        lo = link(bpy.data.objects.new("L", ld)); lo.location = loc
        lo.constraints.new("TRACK_TO").target = target

    area((-4, -5, 6), 900, (1.0, 0.85, 0.7), 4)    # warm key
    area((4, 4, 4), 700, (1.0, 0.45, 0.1), 3)       # burning rim
    area((5, -3, 1.5), 250, (0.45, 0.25, 1.0), 3)   # purple fill

    cd = bpy.data.cameras.new("Cam"); cd.lens = 50
    cam = link(bpy.data.objects.new("Cam", cd)); scene.camera = cam
    cam.constraints.new("TRACK_TO").target = target
    return cam


def shot(cam, visible, cam_loc, tgt, name):
    for o in dragon + egg:
        o.hide_render = o not in visible
    cam.location = cam_loc
    target.location = tgt
    scene.render.filepath = os.path.join(ASSETS, "renders", name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


if RENDER:
    cam = render_setup()
    shot(cam, dragon, (-4.6, -7.4, 3.2), (0, 0.0, 1.6), "dragon_front.png")
    shot(cam, dragon, (7.0, 3.6, 3.8), (0, 0.4, 1.6), "dragon_back.png")
    shot(cam, egg, (-2.2, -5.2, 2.6), (0, 0, 1.25), "egg.png")
    for o in egg:  # lineup: egg beside the dragon
        o.location.x += 3.4; o.location.y += 0.6
    shot(cam, dragon + egg, (-2.6, -11.5, 4.0), (1.5, 0, 1.5), "lineup.png")
    for o in egg:
        o.location.x -= 3.4; o.location.y -= 0.6

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ASSETS, "EclipseAssets.blend"))
print("DONE")
