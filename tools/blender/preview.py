"""Quick Workbench shape previews of whatever geometry exists in the scene."""
import math, os
import bpy
from mathutils import Vector

GLOW_COLOR = (1.0, 0.55, 0.1, 1)


def preview(objects, path, views, res=640, colors=None, color_type="OBJECT"):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = color_type
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_shadows = True
    sh.show_specular_highlight = True
    sc.display.shading.background_type = "VIEWPORT" if hasattr(sh, "background_type") else None
    sc.render.resolution_x = res
    sc.render.resolution_y = res
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("W")
    sc.world.color = (0.05, 0.045, 0.07)
    for ob in objects:
        ob.color = (colors or {}).get(ob.name, _auto_color(ob.name))
    cam = bpy.data.objects.get("PreviewCam")
    if cam is None:
        cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
        sc.collection.objects.link(cam)
    sc.camera = cam
    target = bpy.data.objects.get("PreviewTarget") or bpy.data.objects.new("PreviewTarget", None)
    if target.name not in sc.collection.objects:
        sc.collection.objects.link(target)
    if not cam.constraints:
        cam.constraints.new("TRACK_TO").target = target
    frames = []
    for i, (loc, tgt, lens) in enumerate(views):
        cam.location = loc
        target.location = tgt
        cam.data.lens = lens
        f = path.replace(".png", f"_{i}.png")
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True)
        frames.append(f)
    return frames


def _auto_color(name):
    if "Glow" in name:
        return GLOW_COLOR
    if "Horn" in name or "Spine" in name or "Gold" in name or "Claw" in name and "Body" in name:
        return (0.95, 0.66, 0.2, 1)
    if "Teeth" in name or "Claws" in name:
        return (0.92, 0.88, 0.78, 1)
    if "Membrane" in name:
        return (0.3, 0.1, 0.35, 1)
    if "Disc" in name:
        return (0.02, 0.02, 0.02, 1)
    return (0.22, 0.18, 0.3, 1)
