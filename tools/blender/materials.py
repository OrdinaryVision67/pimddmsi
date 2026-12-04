"""Materials: bake hand-painted vertex colours from a dense mesh onto the faceted low-poly mesh."""
import math, os
import bpy

from eclipse_lib import activate, TEX


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    for nd in list(m.node_tree.nodes):
        m.node_tree.nodes.remove(nd)
    return m


def smart_uv(ob):
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.006)
    bpy.ops.object.mode_set(mode="OBJECT")


def textured(ob, image_path, rough=0.75):
    m = new_mat(ob.name)
    nt = m.node_tree
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(image_path, check_existing=True)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return m


def bake_paint(low, dense, size=1024, extrusion=0.12, attr="Paint"):
    """Bakes `dense`'s painted colour attribute onto `low` (UV'd here); deletes `dense`."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    smart_uv(low)

    src = new_mat(low.name + "_paint")
    nt = src.node_tree
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = attr
    em = nt.nodes.new("ShaderNodeEmission")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(vc.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    dense.data.materials.clear()
    dense.data.materials.append(src)

    img = bpy.data.images.new(low.name + "_Color", size, size, alpha=False)
    tgt = new_mat(low.name + "_bake")
    tn = tgt.node_tree.nodes.new("ShaderNodeTexImage")
    tn.image = img
    tgt.node_tree.nodes.active = tn
    low.data.materials.clear()
    low.data.materials.append(tgt)

    activate(low)
    dense.select_set(True)
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=extrusion,
                        max_ray_distance=extrusion * 2.5, margin=8, use_clear=True)
    path = os.path.join(TEX, low.name + "_Color.png")
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.objects.remove(dense, do_unlink=True)
    textured(low, path)
    bpy.data.materials.remove(src)
    bpy.data.materials.remove(tgt)
    return path


def flat(ob, color, metallic=0.0, rough=0.6, emission=0.0):
    """Untextured part: Roblox code styles these by name (see Config.PartStyles)."""
    m = new_mat(ob.name)
    nt = m.node_tree
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
    m.diffuse_color = (*color, 1)
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.color = (*color, 1)
    return m


# Palette (linear-ish sRGB values; Roblox Config mirrors these)
WHITE = (0.93, 0.94, 0.98)
PALE = (0.74, 0.8, 0.93)
BLUE = (0.16, 0.42, 0.95)
DEEP_BLUE = (0.05, 0.14, 0.5)
SKY = (0.42, 0.7, 1.0)
GOLD = (1.0, 0.72, 0.22)
GOLD_DARK = (0.78, 0.45, 0.1)
NAVY = (0.06, 0.07, 0.17)
MAROON = (0.42, 0.06, 0.14)
TONGUE = (0.8, 0.3, 0.38)
IVORY = (0.97, 0.96, 0.93)
GLOW = (1.0, 0.62, 0.15)
IRIS = (0.3, 0.75, 1.0)
