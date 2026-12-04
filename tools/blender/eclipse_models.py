"""Builds the white Eclipse Requiem Dragon (rigged) and the Eclipse Egg as Roblox-ready FBX models.

Usage:  blender -b --python tools/blender/eclipse_models.py -- <repo_root> [--preview] [--no-bake] [--only dragon|egg]
Writes assets/models/{EclipseRequiemDragon,EclipseEgg}.{blend,fbx} + textures/ + previews/, and the
joint data the game uses (src/shared/Rigs/*.luau). Import the FBX files with Studio's Import 3D.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Vector
import eclipse_lib as L
from eclipse_lib import tris, paint_np, sstep, mix, polyline_dist, spiral
import materials as M

ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None

# Flat-coloured parts, first keyword match wins. Mirrors Config.PartStyles in the game.
FLAT = [("Eyes", M.IRIS, 5.0), ("Shine", (1.0, 1.0, 1.0), 3.0), ("Pupil", (0.01, 0.01, 0.03), 0),
        ("EyeRim", M.NAVY, 0), ("Gold", M.GOLD, 0), ("Band", M.NAVY, 0), ("Emblem", (0.01, 0.01, 0.02), 0),
        ("Glow", M.GLOW, 6.0),
        ("Horns", M.BLUE, 0), ("Spines", M.BLUE, 0), ("Claw", M.GOLD, 0),
        ("Teeth", M.IVORY, 0), ("Bones", M.WHITE, 0), ("Base", (0.08, 0.08, 0.16), 0)]


def style_flat(name, ob):
    for key, color, emission in FLAT:
        if key in name:
            M.flat(ob, color, emission=emission)
            return
    M.flat(ob, M.WHITE)


def stack(*cols):
    return np.stack(cols, 1)


def put(col, mask, color):
    m = np.asarray(mask, dtype=np.float64)
    return col + (np.asarray(color, dtype=np.float64)[None, :] - col) * m[:, None]


# ============================================================ hand-painted markings (dense meshes)
def paint_body(co, n):
    x, y, z = co.T
    nx, ny, nz = n.T
    col = mix(M.WHITE, M.PALE, sstep(0.2, 1.0, -nz) * 0.7)
    # gold plates down the throat, chest and belly
    center = 1 - sstep(0.26, 0.4, np.abs(x))
    front = np.clip(-nz * 0.85 - ny * 0.55, 0, 1)
    plate = center * sstep(0.3, 0.55, front) * (y < 1.35) * (z > 0.55)
    groove = np.sin((y * 0.75 - z * 0.95) * 9.0) < -0.7
    col = put(col, plate, M.GOLD)
    col = put(col, plate * groove, M.GOLD_DARK)
    # blue swirls on shoulder, belly and haunch (both sides)
    side = sstep(0.25, 0.5, np.abs(nx)) * (np.abs(x) > 0.3)
    P = stack(y, z)
    d = np.minimum.reduce([
        polyline_dist(P, spiral((-0.72, 1.38), 0.05, 0.5, 1.2, phase=1.2)),
        polyline_dist(P, spiral((1.0, 1.15), 0.05, 0.52, 1.2, phase=2.4, cw=True)),
        polyline_dist(P, spiral((0.18, 1.5), 0.05, 0.3, 0.9, phase=0.3)),
    ])
    swirl = (1 - sstep(0.075, 0.095, d)) * side
    top = sstep(0.4, 0.75, nz) * (np.abs(x) < 0.5) * (y > -1.7) * (y < 1.45)
    chevrons = (np.sin((y + np.abs(x) * 1.1) * 5.0) > 0.6) * top
    rings = (np.sin((y + np.abs(x) * 0.7) * 6.0) > 0.5) * (y > 1.75)
    return put(col, np.clip(swirl + chevrons + rings, 0, 1), M.BLUE)


def paint_head(co, n):
    x, y, z = co.T
    nx, ny, nz = n.T
    col = mix(M.WHITE, M.PALE, sstep(0.2, 1.0, -nz) * 0.6)
    e = (x / 0.4) ** 2 + ((y + 2.55) / 0.85) ** 2 + ((z - 2.72) / 0.2) ** 2
    col = put(col, (e < 1.25) * (nz < 0.3), M.MAROON)                      # mouth
    col = put(col, (e >= 1.25) * (e < 1.7) * (nz < 0.05), M.NAVY)          # lips
    nose = (x / 0.2) ** 2 + ((y + 3.28) / 0.14) ** 2 + ((z - 3.0) / 0.14) ** 2 < 1
    col = put(col, nose, M.NAVY)
    side = sstep(0.2, 0.45, np.abs(nx)) * (np.abs(x) > 0.25)
    P = stack(y, z)
    d1 = polyline_dist(P, [(-2.55, 3.24), (-2.15, 3.38), (-1.75, 3.52), (-1.45, 3.6)])
    d2 = polyline_dist(P, [(-2.3, 2.98), (-1.95, 2.9), (-1.6, 2.95)])
    stripes = ((d1 < 0.09) | (d2 < 0.08)) * side
    brow = (np.abs(x) * 1.2 + np.abs(y + 2.25) < 0.2) * (nz > 0.55)
    return put(col, np.clip(stripes + brow, 0, 1), M.BLUE)


def paint_jaw(co, n):
    import dragon as D
    th = -D.JAW_OPEN
    c, s = math.cos(th), math.sin(th)
    h = np.array(D.JAW_HINGE)
    r = co - h
    y = r[:, 1] * c - r[:, 2] * s + h[1]
    z = r[:, 1] * s + r[:, 2] * c + h[2]
    x = co[:, 0]
    nz = n[:, 1] * s + n[:, 2] * c
    col = mix(M.WHITE, M.PALE, sstep(0.2, 1.0, -nz) * 0.6)
    e = (x / 0.3) ** 2 + ((y + 2.42) / 0.75) ** 2 + ((z - 2.66) / 0.16) ** 2
    col = put(col, (e < 1.4) * (nz > 0.1), M.TONGUE)
    col = put(col, (e >= 1.4) * (e < 2.3) * (nz > 0.1), M.NAVY)
    return col


def paint_membrane(co, n):
    import dragon as D
    p = co.copy()
    p[:, 0] = np.abs(p[:, 0])
    wr = np.array(D.WRIST)
    d = polyline_dist(p, [tuple(D.SHOULDER), tuple(D.ELBOW), tuple(D.WRIST)])
    col = mix(M.DEEP_BLUE, M.SKY, sstep(0.15, 2.3, d))
    r = np.linalg.norm(p - wr, axis=1)
    ang = np.arctan2(p[:, 2] - wr[2], p[:, 0] - wr[0])
    arcs = (np.abs(np.sin(r * 3.3)) < 0.2) * (r > 0.6) * (d > 0.3)
    fd = np.minimum.reduce([polyline_dist(p, [tuple(D.WRIST), tuple(t)]) for t in D.TIPS])
    lines = np.zeros(len(p), dtype=bool)
    col = put(col, np.clip(arcs + lines, 0, 1), M.GOLD)
    return put(col, d < 0.1, M.WHITE)


def paint_shell(crack_pts):
    import egg as E
    cp = np.array([tuple(p) for p in crack_pts])

    def fn(co, n):
        x, y, z = co.T
        t = (z - E.BASE_Z) / E.H
        col = mix((0.02, 0.02, 0.05), M.NAVY, sstep(0.0, 0.5, t))
        ang = np.arctan2(y, x)
        P = stack(ang * 1.1, z)
        d = np.minimum.reduce([
            polyline_dist(P, spiral((0.35, 1.45), 0.03, 0.5, 1.6, phase=0.8)),
            polyline_dist(P, spiral((1.75, 2.25), 0.03, 0.45, 1.5, phase=2.0, cw=True)),
            polyline_dist(P, spiral((-2.85, 1.55), 0.03, 0.5, 1.6, phase=3.0)),
        ])
        col = put(col, 1 - sstep(0.08, 0.1, d), M.BLUE)
        h = np.modf(np.sin(co @ np.array([12.9898, 78.233, 37.719]) * 7.0) * 43758.5453)[0]
        col = put(col, np.abs(h) > 0.996, (1.0, 0.95, 0.85))
        dc = np.min(np.linalg.norm(co[:, None, :] - cp[None, :, :], axis=2), 1)
        return put(col, (1 - sstep(0.03, 0.09, dc)) * 0.5, M.GOLD)
    return fn


# ============================================================ export helpers
def frame_coords(parts):
    """Creature frame used by the Roblox Rig: origin = bottom-centre of the bounds; (right, up, forward) / height.
    Blender: forward -Y, up +Z, right -X."""
    vs = [o.matrix_world @ v.co for o in parts.values() for v in o.data.vertices]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    origin = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    height = hi.z - lo.z

    def conv(p):
        d = Vector(p) - origin
        return (-d.x / height, d.z / height, -d.y / height)
    return conv, height


def write_rig(stem, parts, pivots):
    conv, height = frame_coords(parts)
    lines = ["-- Generated by tools/blender/eclipse_models.py. Do not edit by hand.",
             "-- Pivot points in the creature frame: (right, up, forward) / total height, origin at the",
             "-- bottom-centre of the model bounds. See src/shared/Rig.luau.",
             "return {", f"\tHeightStuds = {height:.4f},", "\tPivots = {"]
    for name, p in pivots.items():
        r, u, f = conv(p)
        lines.append(f"\t\t{name} = {{ {r:.4f}, {u:.4f}, {f:.4f} }},")
    lines += ["\t},", "}", ""]
    rig_dir = os.path.join(L.ROOT, "src", "shared", "Rigs")
    os.makedirs(rig_dir, exist_ok=True)
    with open(os.path.join(rig_dir, stem + ".luau"), "w") as f:
        f.write("\n".join(lines))


def export(objs, stem, rigged):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(L.OUT, stem + ".fbx"), use_selection=True,
                             object_types={"MESH", "ARMATURE"} if rigged else {"MESH"},
                             path_mode="COPY", embed_textures=True, mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, apply_scale_options="FBX_SCALE_ALL",
                             add_leaf_bones=False, use_armature_deform_only=False, bake_anim=False)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(L.OUT, stem + ".blend"))
    print("EXPORTED", stem)


def report(label, parts):
    total = 0
    for name, ob in parts.items():
        total += tris(ob)
        print(f"  {name:<22} {tris(ob):6d} tris")
    print(f"{label} TRIS {total}")


def preview(parts, stem, views):
    import preview as P
    frames = P.preview(list(parts.values()), os.path.join(L.PREV, stem + ".png"), views, res=560,
                       color_type="TEXTURE")
    print("PREVIEWS", frames)


def voxelize(stem, parts, dense, order, painters, vox, thick=None):
    """Rebuilds every part out of voxels on one shared grid. `order` = who claims a voxel first.
    Painted parts get the shared palette texture; the rest are flat colours styled by name."""
    import voxel as VX
    thick = thick or {}
    src = {name: dense.get(name, ob) for name, ob in parts.items()}
    pts = np.array([tuple(v.co) for ob in src.values() for v in ob.data.vertices])
    grid = VX.Grid(pts.min(0), pts.max(0), vox)
    for name in order + [n for n in parts if n not in order]:
        key = next((k for k in thick if k in name), None)
        grid.add(name, src[name], thick[key] if key else 0.45, painters.get(name))
    palette = VX.Palette()
    out = {}
    for name in parts:
        ob = grid.mesh(name, palette if name in painters else None)
        if ob is None:
            print("  (no voxels for", name + ")")
            continue
        out[name] = ob
    for ob in set(parts.values()) | set(dense.values()):
        bpy.data.objects.remove(ob, do_unlink=True)
    path = palette.save(os.path.join(L.TEX, stem + "_Palette.png"))
    for name, ob in out.items():
        ob.name = ob.data.name = name
        if name in painters:
            M.textured(ob, path)
        else:
            style_flat(name, ob)
    print(f"VOXELS {stem}: size {vox}, grid {grid.shape}, {len(palette.colors)} palette colours")
    return out


DRAGON_ORDER = ["Head_Shine", "Head_Pupil", "Head_Glow_Eyes", "Head_EyeRim", "Head_Teeth", "Jaw_Teeth",
                "Body_Glow_Core", "WingL_Glow_Veins", "WingR_Glow_Veins", "WingL_Claw", "WingR_Claw", "Head_Horns",
                "Body_Spines", "Body_Claws", "Halo_Glow_Ring", "Halo_Band", "WingL_Bones", "WingR_Bones",
                "WingL_Membrane", "WingR_Membrane", "Jaw_Jaw", "Head_Skull", "Body_Body"]
EGG_ORDER = ["Egg_Glow_Cracks", "Egg_Glow_Corona", "Egg_Emblem", "Egg_Gold_Bands", "Egg_Gold_Talons", "Egg_Shell",
             "Egg_Base"]


# ============================================================ dragon
if ONLY in (None, "dragon"):
    L.reset()
    import dragon as D
    parts, dense, arm = D.build_dragon()
    # Big voxel head: scale the head group up about the neck (bones and pivots use the same D.hs()).
    from mathutils import Matrix
    neck, S = np.array(D.NECK), D.HEAD_SCALE
    grow = Matrix.Translation(D.NECK) @ Matrix.Scale(S, 4) @ Matrix.Translation(-D.NECK)
    for group in (parts, dense):
        for name, ob in group.items():
            if name.startswith(("Head_", "Jaw_")):
                ob.data.transform(grow)

    def unscaled(fn):  # the paint recipes are written in the head's original coordinates
        return lambda co, n: fn(neck + (co - neck) / S, n)
    parts = voxelize("EclipseRequiemDragon", parts, dense, DRAGON_ORDER,
                     {"Body_Body": paint_body, "Head_Skull": unscaled(paint_head), "Jaw_Jaw": unscaled(paint_jaw),
                      "WingL_Membrane": paint_membrane, "WingR_Membrane": paint_membrane},
                     vox=0.125, thick={"EyeRim": 0.8, "Glow_Eyes": 0.55, "Pupil": 0.5, "Shine": 0.5})
    D.skin_dragon(parts, arm)
    report("DRAGON", parts)
    print("BONES", len(arm.data.bones))
    write_rig("EclipseRequiemDragon", parts, D.pivots())
    export(list(parts.values()) + [arm], "EclipseRequiemDragon", rigged=True)
    if L.PREVIEW:
        preview(parts, "dragon", [((-7.5, -10.5, 5.0), (0, -0.3, 2.2), 45), ((0, -12, 3.0), (0, 0, 2.2), 45),
                                  ((12, -1.0, 3.2), (0, 0, 2.0), 45), ((7, 9, 6), (0, 0.4, 2.2), 45)])

# ============================================================ egg
if ONLY in (None, "egg"):
    L.reset()
    import egg as E
    parts, dense, crack_pts = E.build_egg()
    parts = voxelize("EclipseEgg", parts, dense, EGG_ORDER, {"Egg_Shell": paint_shell(crack_pts)}, vox=0.1,
                     thick={"Cracks": 0.55, "Gold_Bands": 0.1, "Gold_Talons": 0.2})
    report("EGG", parts)
    emblem = parts["Egg_Emblem"]
    center = sum((v.co for v in emblem.data.vertices), Vector()) / len(emblem.data.vertices)
    write_rig("EclipseEgg", parts, {"Emblem": center, "Top": Vector((0, 0, E.BASE_Z + E.H))})
    export(list(parts.values()), "EclipseEgg", rigged=False)
    if L.PREVIEW:
        preview(parts, "egg", [((-2.6, -6.5, 3.2), (0, 0, 1.9), 50), ((0, -7.5, 2.0), (0, 0, 1.9), 50),
                               ((6.5, 2.0, 3.0), (0, 0, 1.9), 50), ((-3, 5.5, 4.5), (0, 0, 1.9), 50)])
print("DONE")
