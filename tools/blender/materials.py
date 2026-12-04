"""Procedural materials -> baked texture maps (albedo + tangent normal) for Roblox import."""
import math, os
import bpy

from eclipse_lib import activate, TEX


# ------------------------------------------------------------ node helpers
class G:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self.x = 0

    def node(self, kind, **props):
        nd = self.n.new(kind)
        nd.location = (self.x, 0)
        self.x += 180
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.l.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        nd = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        self._in(nd.inputs[0], a)
        if b is not None:
            self._in(nd.inputs[1], b)
        return nd.outputs[0]

    def mix(self, a, b, fac, blend="MIX"):
        nd = self.node("ShaderNodeMix", data_type="RGBA", blend_type=blend, clamp_result=True)
        self._in(nd.inputs[0], fac)
        self._in(nd.inputs[6], a)
        self._in(nd.inputs[7], b)
        return nd.outputs[2]

    def _in(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v if len(v) == 4 else (*v, 1)
        else:
            self.link(v, sock)

    def obj_coords(self):
        return self.node("ShaderNodeTexCoord").outputs["Object"]

    def mask(self, name="Mask"):
        vc = self.node("ShaderNodeVertexColor", layer_name=name)
        sep = self.node("ShaderNodeSeparateColor")
        self.link(vc.outputs["Color"], sep.inputs[0])
        return sep.outputs[0], sep.outputs[1], sep.outputs[2]

    def voronoi(self, scale, coords=None, feature="F1"):
        nd = self.node("ShaderNodeTexVoronoi", feature=feature)
        nd.inputs["Scale"].default_value = scale
        self.link(coords or self.obj_coords(), nd.inputs["Vector"])
        return nd

    def noise(self, scale, detail=4.0, coords=None):
        nd = self.node("ShaderNodeTexNoise")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        self.link(coords or self.obj_coords(), nd.inputs["Vector"])
        return nd

    def ramp(self, fac, stops):
        nd = self.node("ShaderNodeValToRGB")
        cr = nd.color_ramp
        while len(cr.elements) > len(stops):
            cr.elements.remove(cr.elements[-1])
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position = pos
            el.color = col if len(col) == 4 else (*col, 1)
        self.link(fac, nd.inputs[0])
        return nd.outputs[0]


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    for nd in list(m.node_tree.nodes):
        m.node_tree.nodes.remove(nd)
    return m


# ------------------------------------------------------------ material recipes
# Each recipe returns (material, albedo_socket, height_socket_or_None, roughness)
def scales(name, belly=True, scale=16.0):
    m = new_mat(name)
    g = G(m)
    R, Gm, B = g.mask()
    vor = g.voronoi(scale)
    cell = g.ramp(vor.outputs["Distance"], [(0.0, (0.085, 0.055, 0.14)), (0.55, (0.04, 0.028, 0.07)),
                                            (0.85, (0.012, 0.008, 0.022))])
    nz = g.noise(3.0, 3.0)
    base = g.mix(cell, g.ramp(nz.outputs["Fac"], [(0.3, (0.03, 0.02, 0.06)), (0.7, (0.07, 0.03, 0.1))]), 0.35)
    # violet sheen on top-facing surfaces
    col = g.mix(base, (0.2, 0.08, 0.32), g.math("MULTIPLY", Gm, 0.45))
    height = g.math("MULTIPLY", vor.outputs["Distance"], -1.0)
    if belly:
        z = g.node("ShaderNodeSeparateXYZ")
        g.link(g.obj_coords(), z.inputs[0])
        bands = g.math("SINE", g.math("MULTIPLY", z.outputs["Z"], 15.0))
        groove = g.ramp(bands, [(0.0, (0.12, 0.04, 0.02)), (0.3, (0.62, 0.36, 0.09)), (0.9, (0.9, 0.6, 0.2))])
        col = g.mix(col, groove, R)
        height = g.mix(height, g.math("MULTIPLY", bands, 0.6), R)
    # ember glow bleeding from the chest core / maw
    col = g.mix(col, (0.9, 0.25, 0.03), g.math("MULTIPLY", B, 0.85))
    return m, col, height, 0.42


def membrane(name):
    m = new_mat(name)
    g = G(m)
    R, Gm, B = g.mask()
    nz = g.noise(5.0, 6.0)
    base = g.ramp(R, [(0.0, (0.07, 0.015, 0.1)), (0.55, (0.2, 0.03, 0.18)), (0.85, (0.7, 0.12, 0.04)),
                      (1.0, (1.0, 0.45, 0.1))])
    col = g.mix(base, (0.02, 0.0, 0.03), g.math("MULTIPLY", nz.outputs["Fac"], 0.35))
    vor = g.voronoi(7.0, feature="DISTANCE_TO_EDGE")
    veins = g.ramp(vor.outputs["Distance"], [(0.0, (0.0, 0.0, 0.0)), (0.04, (1, 1, 1))])
    col = g.mix((0.03, 0.0, 0.03), col, veins)
    return m, col, vor.outputs["Distance"], 0.6


def egg_shell(name):
    m = new_mat(name)
    g = G(m)
    R, Gm, B = g.mask()
    nz = g.noise(2.2, 8.0)
    neb = g.ramp(nz.outputs["Fac"], [(0.25, (0.012, 0.008, 0.03)), (0.5, (0.09, 0.03, 0.17)),
                                     (0.62, (0.28, 0.07, 0.3)), (0.75, (0.05, 0.03, 0.14))])
    stars = g.voronoi(55.0)
    star = g.ramp(stars.outputs["Distance"], [(0.0, (1.0, 0.85, 0.6)), (0.06, (0, 0, 0))])
    col = g.mix(neb, star, 1.0, blend="ADD")
    vor = g.voronoi(9.0)
    scales_h = g.math("MULTIPLY", vor.outputs["Distance"], -1.0)
    rim = g.ramp(vor.outputs["Distance"], [(0.0, (1, 1, 1)), (0.7, (1, 1, 1)), (0.95, (0.45, 0.4, 0.5))])
    col = g.mix(col, rim, 1.0, blend="MULTIPLY")
    # warm glow around the cracks
    col = g.mix(col, (1.0, 0.35, 0.05), g.math("MULTIPLY", R, 0.9))
    return m, col, scales_h, 0.3


# ------------------------------------------------------------ baking
def smart_uv(ob):
    activate(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")


def _image(name, size, non_color=False):
    img = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


def bake(ob, recipe, size=1024, normal=True, bump_strength=1.0):
    """Bakes recipe(name) onto ob; replaces its material with a simple image-based Principled."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 1
    smart_uv(ob)
    mat, albedo, height, rough = recipe(ob.name + "_src")
    g = G(mat)
    out = g.node("ShaderNodeOutputMaterial")
    emis = g.node("ShaderNodeEmission")
    g.link(albedo, emis.inputs["Color"])
    g.link(emis.outputs[0], out.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(mat)

    col_img = _image(ob.name + "_Color", size)
    tex = g.node("ShaderNodeTexImage")
    tex.image = col_img
    g.n.active = tex
    activate(ob)
    bpy.ops.object.bake(type="EMIT", margin=6, use_clear=True)
    col_path = os.path.join(TEX, ob.name + "_Color.png")
    col_img.filepath_raw = col_path
    col_img.file_format = "PNG"
    col_img.save()

    nrm_path = None
    if normal and height is not None:
        bsdf = g.node("ShaderNodeBsdfPrincipled")
        bump = g.node("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        bump.inputs["Distance"].default_value = 0.06
        g.link(height, bump.inputs["Height"])
        g.link(bump.outputs["Normal"], bsdf.inputs["Normal"])
        g.link(bsdf.outputs[0], out.inputs["Surface"])
        nrm_img = _image(ob.name + "_Normal", size, non_color=True)
        tex2 = g.node("ShaderNodeTexImage")
        tex2.image = nrm_img
        g.n.active = tex2
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=6, use_clear=True)
        nrm_path = os.path.join(TEX, ob.name + "_Normal.png")
        nrm_img.filepath_raw = nrm_path
        nrm_img.file_format = "PNG"
        nrm_img.save()

    final = new_mat(ob.name)
    g2 = G(final)
    bsdf = g2.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    t = g2.node("ShaderNodeTexImage")
    t.image = bpy.data.images.load(col_path, check_existing=True)
    g2.link(t.outputs["Color"], bsdf.inputs["Base Color"])
    if nrm_path:
        t2 = g2.node("ShaderNodeTexImage")
        t2.image = bpy.data.images.load(nrm_path, check_existing=True)
        t2.image.colorspace_settings.name = "Non-Color"
        nm = g2.node("ShaderNodeNormalMap")
        g2.link(t2.outputs["Color"], nm.inputs["Color"])
        g2.link(nm.outputs["Normal"], bsdf.inputs["Normal"])
    o = g2.node("ShaderNodeOutputMaterial")
    g2.link(bsdf.outputs[0], o.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(final)
    bpy.data.materials.remove(mat)
    return col_path, nrm_path


def flat(ob, color, metallic=0.0, rough=0.5, emission=0.0):
    """Untextured part: Roblox code styles these by name (Gold / Glow / Teeth...)."""
    m = new_mat(ob.name)
    g = G(m)
    bsdf = g.node("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emission
    o = g.node("ShaderNodeOutputMaterial")
    g.link(bsdf.outputs[0], o.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.color = (*color, 1)
    return m


GOLD = (1.0, 0.66, 0.2)
IVORY = (0.93, 0.88, 0.76)
EMBER = (1.0, 0.5, 0.08)
DARK = (0.03, 0.02, 0.05)
