"""Lit Cycles beauty renders of the exported models (what they look like with gold + glow).

Usage: blender -b --python tools/blender/render_beauty.py -- <repo_root> [samples] [res]
GPU users: set Preferences > System > Cycles device first; this script uses GPU when available.
"""
import math, os, sys
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
ROOT = os.path.abspath(args[0])
SAMPLES = int(args[1]) if len(args) > 1 else 48
RES = int(args[2]) if len(args) > 2 else 900
OUT = os.path.join(ROOT, "assets", "models", "renders")
os.makedirs(OUT, exist_ok=True)


def setup(scene):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.get_devices()
        if any(d.type != "CPU" for d in prefs.devices):
            scene.cycles.device = "GPU"
    except Exception:
        pass
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    scene.render.resolution_x = RES
    scene.render.resolution_y = RES
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Punchy"
    w = bpy.data.worlds.new("Night")
    scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.008, 0.005, 0.014, 1)
    for mat in bpy.data.materials:  # punch up glow parts
        if "Glow" in mat.name and mat.node_tree:
            b = mat.node_tree.nodes.get("Principled BSDF")
            if b:
                b.inputs["Emission Strength"].default_value = 14
    bpy.ops.mesh.primitive_plane_add(size=60)
    floor = bpy.context.active_object
    fm = bpy.data.materials.new("Floor")
    fm.use_nodes = True
    fb = fm.node_tree.nodes["Principled BSDF"]
    fb.inputs["Base Color"].default_value = (0.018, 0.012, 0.024, 1)
    fb.inputs["Roughness"].default_value = 0.18
    floor.data.materials.append(fm)
    target = bpy.data.objects.new("T", None)
    scene.collection.objects.link(target)

    def area(loc, energy, color, size):
        ld = bpy.data.lights.new("A", "AREA")
        ld.energy, ld.color, ld.size = energy, color, size
        lo = bpy.data.objects.new("A", ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.constraints.new("TRACK_TO").target = target

    area((-5, -6, 7), 1300, (1.0, 0.86, 0.72), 5)      # warm key
    area((5, 5, 5), 2600, (1.0, 0.42, 0.08), 3)        # ember rim
    area((6, -4, 1.5), 500, (0.5, 0.3, 1.0), 4)        # violet fill
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.constraints.new("TRACK_TO").target = target
    return cam, target


for stem, shots in (
    ("EclipseRequiemDragon", [((-6.2, -10.5, 4.4), (0, 0.1, 2.35), 50, "dragon_hero"),
                              ((7.5, 6.5, 4.6), (0, 0.4, 2.3), 50, "dragon_back")]),
    ("EclipseEgg", [((-3.6, -8.0, 3.2), (0, 0, 1.75), 50, "egg_hero")]),
):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT, "assets", "models", stem + ".blend"))
    sc = bpy.context.scene
    cam, target = setup(sc)
    for loc, tgt, lens, name in shots:
        cam.location, target.location, cam.data.lens = loc, tgt, lens
        sc.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("RENDERED", name)
