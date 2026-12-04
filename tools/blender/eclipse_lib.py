"""Eclipse Requiem Dragon + Eclipse Egg: real Blender models for Roblox.

Run:  blender -b --python tools/blender/eclipse_models.py -- <repo_root> [--preview] [--no-bake]
Output (assets/models/):
  EclipseRequiemDragon.blend / .fbx   EclipseEgg.blend / .fbx   textures/*.png
  previews/*.png (Workbench shape previews when --preview)

Conventions: Z up, creature faces -Y, 1 unit = 1 stud at import scale 1.
Part names are "<Group>_<Part>". Code animates by group (Head, Jaw, WingL, WingR, Halo, Body)
and turns any part with "Glow" in its name into Neon.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Quaternion, Matrix
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["."]
ROOT = os.path.abspath(args[0])
PREVIEW = "--preview" in args
BAKE = "--no-bake" not in args
OUT = os.path.join(ROOT, "assets", "models")
TEX = os.path.join(OUT, "textures")
PREV = os.path.join(OUT, "previews")
for d in (OUT, TEX, PREV):
    os.makedirs(d, exist_ok=True)


# ============================================================ basics
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def scene():
    return bpy.context.scene


def link(ob):
    scene().collection.objects.link(ob)
    return ob


def activate(ob):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def apply_mods(ob):
    activate(ob)
    for md in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)


def apply_xform(ob):
    activate(ob)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def join(name, obs):
    obs = [o for o in obs if o]
    activate(obs[0])
    for o in obs[1:]:
        o.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = ob.data.name = name
    apply_xform(ob)
    return ob


def smooth_shade(ob, angle=None):
    activate(ob)
    if angle is None:
        bpy.ops.object.shade_smooth()
    else:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def quat_from_x(direction):
    return Vector((1, 0, 0)).rotation_difference(Vector(direction).normalized())


# ============================================================ metaballs -> clean mesh
class MB:
    """Collects metaball elements; build() converts to a remeshed, decimated mesh."""

    def __init__(self, name, threshold=0.6, rscale=1.0):
        self.data = bpy.data.metaballs.new("MB_" + name)
        self.data.threshold = threshold
        self.data.resolution = 0.05
        self.data.render_resolution = 0.05
        self.ob = link(bpy.data.objects.new("MB_" + name, self.data))
        self.name = name
        # Visible radius of a metaball is ~0.67 x its influence radius at threshold 0.6.
        self.k = rscale

    def ball(self, co, r, stiff=2.0, neg=False):
        e = self.data.elements.new(type="BALL")
        e.co, e.radius, e.stiffness, e.use_negative = co, r * self.k, stiff, neg
        return e

    def ellipsoid(self, co, r, size, rot=None, stiff=2.0, neg=False):
        e = self.data.elements.new(type="ELLIPSOID")
        e.co, e.radius, e.stiffness, e.use_negative = co, r * self.k, stiff, neg
        e.size_x, e.size_y, e.size_z = size
        if rot is not None:
            e.rotation = rot
        return e

    def capsule(self, p0, p1, r, stiff=2.0):
        p0, p1 = Vector(p0), Vector(p1)
        e = self.data.elements.new(type="CAPSULE")
        e.co = (p0 + p1) / 2
        e.radius, e.stiffness = r * self.k, stiff
        e.size_x = (p1 - p0).length / 2
        e.rotation = quat_from_x(p1 - p0)
        return e

    def chain(self, pts, radii, stiff=2.0):
        for i in range(len(pts) - 1):
            self.capsule(pts[i], pts[i + 1], (radii[i] + radii[i + 1]) / 2, stiff)
            self.ball(pts[i + 1], radii[i + 1] * 1.05, stiff)

    def build(self, voxel=0.03, target_tris=6000, smooth=6):
        activate(self.ob)
        bpy.ops.object.convert(target="MESH")
        ob = bpy.context.active_object
        ob.name = self.name
        rm = ob.modifiers.new("Remesh", "REMESH")
        rm.mode, rm.voxel_size, rm.use_smooth_shade = "VOXEL", voxel, True
        cs = ob.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
        cs.iterations, cs.smooth_type, cs.use_only_smooth = smooth, "LENGTH_WEIGHTED", True
        apply_mods(ob)
        decimate_to(ob, target_tris)
        smooth_shade(ob)
        return ob


def decimate_to(ob, target):
    n = tris(ob)
    if n > target:
        d = ob.modifiers.new("Dec", "DECIMATE")
        d.ratio = target / n
        d.use_collapse_triangulate = True
        apply_mods(ob)


# ============================================================ tubes, spikes, sheets
def tube(name, pts, radii, subdiv=2, flat=1.0):
    """Skin-modifier tube through points; flat<1 squashes it sideways (blade-like)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [(i, i + 1) for i in range(len(pts) - 1)], [])
    ob = link(bpy.data.objects.new(name, me))
    activate(ob)
    ob.modifiers.new("Skin", "SKIN")
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = (r, r * flat)
    sv[0].use_root = True
    sd = ob.modifiers.new("Sub", "SUBSURF")
    sd.levels = sd.render_levels = subdiv
    apply_mods(ob)
    smooth_shade(ob)
    return ob


def curved_spike(name, base, direction, length, r, curl=(0, 0, 0), flat=1.0, segs=4):
    """A tapered, optionally curling spike/claw/horn from base along direction."""
    d = Vector(direction).normalized()
    c = Vector(curl)
    pts, radii = [], []
    for i in range(segs + 1):
        t = i / segs
        pts.append(Vector(base) + d * length * t + c * (t * t) * length)
        radii.append(max(0.004, r * (1 - t) ** 0.9))
    return tube(name, pts, radii, subdiv=2, flat=flat)


def sheet(name, outline, thickness=0.03, subdiv=2, cup=None):
    """Filled polygon -> triangulated, subdivided, optionally cupped, solidified."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in outline], [], [list(range(len(outline)))])
    ob = link(bpy.data.objects.new(name, me))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    for _ in range(subdiv):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
    bmesh.ops.beautify_fill(bm, faces=bm.faces, edges=bm.edges)
    if cup:
        for v in bm.verts:
            v.co += cup(v.co)
    bm.to_mesh(me)
    bm.free()
    so = ob.modifiers.new("Solid", "SOLIDIFY")
    so.thickness, so.offset = thickness, 0
    apply_mods(ob)
    smooth_shade(ob, 50)
    return ob


def mirror_copy(ob, name):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name
    link(cp)
    cp.scale.x = -1
    apply_xform(cp)
    activate(cp)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.flip_normals()
    bpy.ops.object.mode_set(mode="OBJECT")
    return cp


def surface_point(ob, origin, direction, offset=0.0):
    """Raycast onto ob (world == object space after apply) to seat details on the skin."""
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    hit, normal, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    if hit is None:
        return Vector(origin), Vector(direction).normalized() * -1
    return hit + normal * offset, normal


def uv_sphere(name, co, r, scale=(1, 1, 1), rot=(0, 0, 0), seg=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=r, location=co, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    apply_xform(ob)
    smooth_shade(ob)
    return ob


def torus(name, co, R, r, rot=(0, 0, 0), maj=64, mnr=10):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=maj, minor_segments=mnr,
                                     location=co, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    apply_xform(ob)
    smooth_shade(ob)
    return ob


# ============================================================ colour masks (vertex colours)
def paint(ob, fn, attr="Mask"):
    """fn(co, normal) -> (r, g, b). Stored per corner; drives the baked texture."""
    me = ob.data
    if attr in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[attr])
    ca = me.color_attributes.new(attr, "FLOAT_COLOR", "CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            v = me.vertices[me.loops[li].vertex_index]
            r, g, b = fn(v.co, v.normal)
            ca.data[li].color = (r, g, b, 1)
    return ob


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)
