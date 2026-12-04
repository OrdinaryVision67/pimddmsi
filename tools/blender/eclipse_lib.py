"""Shared Blender helpers for the Eclipse models.

Style target: voxel pets. Shapes are blocked out as smooth meshes here, then tools/blender/voxel.py
rebuilds them from cubes on one grid and colours each voxel from the paint recipes in
eclipse_models.py (one palette swatch per colour).
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector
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


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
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


def facet(ob):
    activate(ob)
    bpy.ops.object.shade_flat()
    return ob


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


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def quat_from(axis, direction):
    return Vector(axis).rotation_difference(Vector(direction).normalized())


def decimate_to(ob, target):
    n = tris(ob)
    if n > target:
        d = ob.modifiers.new("Dec", "DECIMATE")
        d.ratio = target / n
        d.use_collapse_triangulate = True
        apply_mods(ob)


def duplicate(ob, name):
    cp = ob.copy()
    cp.data = ob.data.copy()
    cp.name = name
    return link(cp)


# ============================================================ metaballs -> faceted mesh (+ dense copy)
class MB:
    def __init__(self, name, rscale=1.35, threshold=0.6):
        self.data = bpy.data.metaballs.new("MB_" + name)
        self.data.threshold = threshold
        self.data.resolution = self.data.render_resolution = 0.05
        self.ob = link(bpy.data.objects.new("MB_" + name, self.data))
        self.name = name
        self.k = rscale  # visible radius is ~0.7 x influence radius at threshold 0.6

    def ball(self, co, r, stiff=2.0, neg=False):
        e = self.data.elements.new(type="BALL")
        e.co, e.radius, e.stiffness, e.use_negative = co, r * self.k, stiff, neg

    def ellipsoid(self, co, r, size, rot=None, stiff=2.0, neg=False):
        e = self.data.elements.new(type="ELLIPSOID")
        e.co, e.radius, e.stiffness, e.use_negative = co, r * self.k, stiff, neg
        e.size_x, e.size_y, e.size_z = size
        if rot is not None:
            e.rotation = rot

    def capsule(self, p0, p1, r, stiff=2.0):
        p0, p1 = Vector(p0), Vector(p1)
        e = self.data.elements.new(type="CAPSULE")
        e.co = (p0 + p1) / 2
        e.radius, e.stiffness = r * self.k, stiff
        e.size_x = (p1 - p0).length / 2
        e.rotation = quat_from((1, 0, 0), p1 - p0)

    def chain(self, pts, radii):
        for i in range(len(pts) - 1):
            self.capsule(pts[i], pts[i + 1], (radii[i] + radii[i + 1]) / 2)
            self.ball(pts[i + 1], radii[i + 1] * 1.05)

    def build(self, target_tris, voxel=0.024, smooth=6, hi=True):
        """Returns (low faceted mesh, dense smooth copy for painting) - or just low."""
        activate(self.ob)
        bpy.ops.object.convert(target="MESH")
        ob = bpy.context.active_object
        ob.name = self.name
        rm = ob.modifiers.new("Remesh", "REMESH")
        rm.mode, rm.voxel_size = "VOXEL", voxel
        cs = ob.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
        cs.iterations, cs.smooth_type, cs.use_only_smooth = smooth, "LENGTH_WEIGHTED", True
        apply_mods(ob)
        dense = duplicate(ob, self.name + "_HI") if hi else None
        decimate_to(ob, target_tris)
        facet(ob)
        return (ob, dense) if hi else ob


# ============================================================ tubes, spikes, sheets, decals
def tube(name, pts, radii, subdiv=1, flat=1.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [(i, i + 1) for i in range(len(pts) - 1)], [])
    ob = link(bpy.data.objects.new(name, me))
    activate(ob)
    ob.modifiers.new("Skin", "SKIN")
    sv = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sv[i].radius = (r, r * flat)
    sv[0].use_root = True
    if subdiv > 0:
        sd = ob.modifiers.new("Sub", "SUBSURF")
        sd.levels = sd.render_levels = subdiv
    apply_mods(ob)
    return facet(ob)


def curved_spike(name, base, direction, length, r, curl=(0, 0, 0), flat=1.0, segs=3):
    d = Vector(direction).normalized()
    c = Vector(curl)
    pts, radii = [], []
    for i in range(segs + 1):
        t = i / segs
        pts.append(Vector(base) + d * length * t + c * (t * t) * length)
        radii.append(max(0.004, r * (1 - t) ** 0.9))
    return tube(name, pts, radii, subdiv=1, flat=flat)


def spike3(name, base, direction, length, radius, squash=1.0):
    """Three-sided faceted spike (teeth, crystal spines)."""
    d = Vector(direction).normalized()
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=radius, radius2=0, depth=length,
                                    location=Vector(base) + d * length / 2)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (1, squash, 1)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = quat_from((0, 0, 1), d)
    apply_xform(ob)
    return facet(ob)


def _fill(name, outline, subdiv, cup=None):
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
    return ob


def sheet(name, outline, thickness=0.03, subdiv=1, cup=None):
    ob = _fill(name, outline, subdiv, cup)
    so = ob.modifiers.new("Solid", "SOLIDIFY")
    so.thickness, so.offset = thickness, 0
    apply_mods(ob)
    return facet(ob)


def decal(name, outline2d, center, normal, axis_u, target, offset, thickness=0.012, subdiv=2):
    """Flat painted-on shape (eye parts) shrink-wrapped onto `target`'s surface."""
    n = Vector(normal).normalized()
    u = Vector(axis_u).normalized()
    v = n.cross(u).normalized()
    pts = [Vector(center) + u * a + v * b for a, b in outline2d]
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(n) < 0:
        pts.reverse()
    ob = _fill(name, pts, subdiv)
    sw = ob.modifiers.new("Wrap", "SHRINKWRAP")
    sw.target = target
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE_SURFACE"
    sw.offset = offset
    so = ob.modifiers.new("Solid", "SOLIDIFY")
    so.thickness, so.offset = thickness, 1
    apply_mods(ob)
    return facet(ob)


def mirror_copy(ob, name):
    cp = duplicate(ob, name)
    cp.scale.x = -1
    apply_xform(cp)
    activate(cp)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)  # mirroring turns the faces inside out
    bpy.ops.object.mode_set(mode="OBJECT")
    return cp


def surface_point(ob, origin, direction, offset=0.0):
    bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
    hit, normal, _, _ = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    if hit is None:
        return Vector(origin), -Vector(direction).normalized()
    return hit + normal * offset, normal


def ico(name, co, r, scale=(1, 1, 1), subdiv=1, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=r, location=co, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    apply_xform(ob)
    return facet(ob)


def torus(name, co, R, r, rot=(0, 0, 0), maj=32, mnr=6):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=maj, minor_segments=mnr,
                                     location=co, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    apply_xform(ob)
    return facet(ob)


# ============================================================ numpy painting
def vertex_arrays(ob):
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    nm = np.empty(n * 3, dtype=np.float64)
    try:
        me.vertex_normals.foreach_get("vector", nm)
    except AttributeError:
        me.vertices.foreach_get("normal", nm)
    return co.reshape(n, 3), nm.reshape(n, 3)


def paint_np(ob, fn, attr="Paint"):
    co, nm = vertex_arrays(ob)
    rgb = np.clip(fn(co, nm), 0, 1)
    me = ob.data
    if attr in me.color_attributes:
        me.color_attributes.remove(me.color_attributes[attr])
    ca = me.color_attributes.new(attr, "FLOAT_COLOR", "POINT")
    rgba = np.concatenate([rgb, np.ones((len(rgb), 1))], 1).astype(np.float32)
    ca.data.foreach_set("color", rgba.ravel())
    return ob


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    a = np.broadcast_to(np.asarray(a, dtype=np.float64), (len(t), 3))
    b = np.broadcast_to(np.asarray(b, dtype=np.float64), (len(t), 3))
    return a + (b - a) * np.asarray(t)[:, None]


def polyline_dist(P, pts, chunk=20000):
    """Min distance from points P (N,k) to a polyline pts (M,k)."""
    pts = np.asarray(pts, dtype=np.float64)
    A, B = pts[:-1], pts[1:]
    AB = B - A
    L2 = np.maximum((AB * AB).sum(1), 1e-12)
    out = np.empty(len(P))
    for s in range(0, len(P), chunk):
        p = P[s:s + chunk, None, :]
        AP = p - A[None]
        t = np.clip((AP * AB[None]).sum(2) / L2[None], 0, 1)
        d = AP - t[..., None] * AB[None]
        out[s:s + chunk] = np.sqrt((d * d).sum(2)).min(1)
    return out


def spiral(c, r0, r1, turns, phase=0.0, n=90, cw=False):
    th = np.linspace(0, turns * 2 * math.pi, n)
    r = r0 + (r1 - r0) * th / th[-1]
    sgn = -1 if cw else 1
    return np.stack([c[0] + r * np.cos(sgn * th + phase), c[1] + r * np.sin(sgn * th + phase)], 1)
