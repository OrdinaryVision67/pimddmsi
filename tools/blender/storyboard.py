"""Hatch storyboard: renders one frame per beat with the real models, then adds the UI text.

Usage: blender -b --python tools/blender/storyboard.py -- <repo_root> [samples] [width]
Output: assets/storyboard/NN_<beat>.png and assets/storyboard/storyboard.png (contact sheet).
"""
import math, os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ROOT = os.path.abspath(args[0])
SAMPLES = int(args[1]) if len(args) > 1 else 24
W = int(args[2]) if len(args) > 2 else 640
H = W * 9 // 16
MODELS = os.path.join(ROOT, "assets", "models")
OUT = os.path.join(ROOT, "assets", "storyboard")
os.makedirs(OUT, exist_ok=True)


def base_scene(world_rgb, strength=1.0):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    w = bpy.data.worlds.new("W")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*world_rgb, 1)
    bg.inputs[1].default_value = strength
    t = bpy.data.objects.new("T", None)
    sc.collection.objects.link(t)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.constraints.new("TRACK_TO").target = t
    return sc, cam, t


def light(kind, loc, energy, color, size=3, target=None):
    ld = bpy.data.lights.new("L", kind)
    ld.energy, ld.color = energy, color
    if kind == "AREA":
        ld.size = size
    lo = bpy.data.objects.new("L", ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.location = loc
    if target:
        lo.constraints.new("TRACK_TO").target = target
    return lo


def emissive(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (*color, 1)
    e.inputs[1].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def flat_black(name="Black"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.004, 0.003, 0.006, 1)
    b.inputs["Roughness"].default_value = 0.55
    return m


def set_glow(strength):
    for mat in bpy.data.materials:
        if "Glow" in mat.name and mat.node_tree and mat.node_tree.nodes.get("Principled BSDF"):
            mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength


def model_parts():
    return [o for o in bpy.context.scene.objects if o.type == "MESH" and "_" in o.name]


def silhouette(keep_glow=("Eyes",)):
    black = flat_black()
    for o in model_parts():
        if not any(k in o.name for k in keep_glow):
            o.data.materials.clear()
            o.data.materials.append(black)


def eclipse_sun(center, radius, corona_strength=12.0):
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=radius, fill_type="NGON", location=center,
                                      rotation=(math.radians(90), 0, 0))
    disc = bpy.context.active_object
    disc.data.materials.append(emissive("SunCore", (0, 0, 0), 0))
    bpy.ops.mesh.primitive_torus_add(major_radius=radius * 1.03, minor_radius=radius * 0.05, location=center,
                                     rotation=(math.radians(90), 0, 0), major_segments=96)
    ring = bpy.context.active_object
    ring.data.materials.append(emissive("Corona", (1.0, 0.55, 0.12), corona_strength))
    # soft glow halo behind
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=radius * 1.6, fill_type="NGON",
                                      location=center + Vector((0, 0.3, 0)), rotation=(math.radians(90), 0, 0))
    halo = bpy.context.active_object
    m = bpy.data.materials.new("HaloGrad")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / (radius * 1.6),) * 3
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = (1.0, 0.35, 0.06, 1)
    mix = nt.nodes.new("ShaderNodeMath")
    mix.operation = "POWER"
    mix.inputs[1].default_value = 2.2
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(tc.outputs["Object"], mp.inputs[0])
    nt.links.new(mp.outputs[0], grad.inputs[0])
    nt.links.new(grad.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[0], e.inputs[1])
    nt.links.new(e.outputs[0], o.inputs[0])
    halo.data.materials.append(m)
    return disc, ring, halo


def god_rays(center, n=18, length=40, color=(1.0, 0.75, 0.35), strength=3.0):
    mat = emissive("Ray", color, strength)
    for i in range(n):
        a = i / n * math.tau
        verts = [(0, 0, 0), (math.cos(a - 0.035) * length, 0, math.sin(a - 0.035) * length),
                 (math.cos(a + 0.035) * length, 0, math.sin(a + 0.035) * length)]
        me = bpy.data.meshes.new("Ray")
        me.from_pydata(verts, [], [(0, 1, 2)])
        ob = bpy.data.objects.new("Ray", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = center
        me.materials.append(mat)


def render(name):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(OUT, name + "_raw.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


def open_model(stem):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(MODELS, stem + ".blend"))


def roar_pose(t=0.35):
    """Poses the rig mid-roar with the game's own motion data (PetMotion.json)."""
    import motion as MO
    arm = bpy.data.objects.get("EclipseRig")
    if not arm:
        return
    mo = MO.load(ROOT)
    height = max((o.matrix_world @ v.co).z for o in bpy.context.scene.objects if o.type == "MESH"
                 for v in o.data.vertices)
    MO.apply(arm, MO.blend(MO.sample(mo, "Idle", t), MO.sample(mo, "Roar", t), 1.0), height)


# --------------------------------------------------------------- beats
# 01 egg + odds counter (dusk, cracks hot)
open_model("EclipseEgg")
sc, cam, t = base_scene((0.03, 0.02, 0.06), 1.0)
set_glow(10)
light("AREA", (-4, -5, 6), 900, (1.0, 0.82, 0.7), 5, t)
light("AREA", (4, 4, 4), 1500, (1.0, 0.4, 0.1), 3, t)
bpy.ops.mesh.primitive_plane_add(size=60)
cam.location, t.location, cam.data.lens = (-1.2, -6.2, 1.6), (0, 0, 2.0), 40
render("01_egg")

# 02 the egg at breaking point: hotter cracks, light leaking, dutch angle
set_glow(28)
cam.location, t.location, cam.data.lens = (0.9, -5.0, 2.2), (0, 0, 2.05), 46
cam.rotation_mode = "XYZ"
render("02_breaking")

# 04 eyes in the dark (dragon fully black except eyes, crimson haze)
open_model("EclipseRequiemDragon")
sc, cam, t = base_scene((0.035, 0.004, 0.006), 1.0)
silhouette(keep_glow=("Eyes",))
set_glow(30)
cam.location, t.location, cam.data.lens = (0, -8.2, 3.5), (0, -2.4, 3.15), 62
render("04_eyes")

# 05 silhouette against the eclipse
eclipse_sun(Vector((0, 9, 4.2)), 4.2)
light("AREA", (0, 6, 4), 2500, (1.0, 0.45, 0.1), 6, t)
cam.location, t.location, cam.data.lens = (0, -10.5, 2.6), (0, 0, 2.9), 42
render("05_silhouette")

# 06 gold line-art outline (Freestyle) over the black silhouette
sc.render.use_freestyle = True
sc.render.line_thickness_mode = "ABSOLUTE"
sc.render.line_thickness = 2.2
ls = sc.view_layers[0].freestyle_settings.linesets[0] if sc.view_layers[0].freestyle_settings.linesets else \
    sc.view_layers[0].freestyle_settings.linesets.new("L")
if ls.linestyle is None:
    ls.linestyle = bpy.data.linestyles.new("Gold")
ls.linestyle.color = (1.0, 0.78, 0.3)
ls.linestyle.thickness = 2.4
render("06_outline")
sc.render.use_freestyle = False

# 08 reveal: full colour, god rays, text stack added later
open_model("EclipseRequiemDragon")
sc, cam, t = base_scene((0.06, 0.02, 0.03), 1.0)
set_glow(9)
roar_pose()
eclipse_sun(Vector((0, 12, 4.6)), 4.6, corona_strength=20)
god_rays(Vector((0, 11.8, 4.6)), n=22, color=(1.0, 0.5, 0.15), strength=0.45)
light("AREA", (-4, -7, 6), 2200, (1.0, 0.86, 0.7), 6, t)
light("AREA", (5, 3, 5), 3000, (1.0, 0.45, 0.1), 4, t)
light("AREA", (6, -4, 1.5), 600, (0.55, 0.3, 1.0), 4, t)
cam.location, t.location, cam.data.lens = (0, -13.0, 1.4), (0, 0, 1.55), 34
render("08_reveal")

# Compose text overlays + contact sheet with Pillow (outside Blender's Python).
subprocess.run([os.environ.get("ECLIPSE_PYTHON", "python3"),
                os.path.join(os.path.dirname(__file__), "storyboard_text.py"), ROOT], check=False)
print("DONE")
