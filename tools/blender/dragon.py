"""White Eclipse Requiem Dragon: faceted Roblox-pet style, rigged for code-driven animation.

Geometry + armature + skin weights. Painting/baking/export live in eclipse_models.py.
Blender space: Z up, the dragon faces -Y, its left side is +X.
"""
import math
import numpy as np
import bpy
from mathutils import Vector, Euler

from eclipse_lib import (MB, tube, curved_spike, spike3, sheet, decal, mirror_copy, surface_point, torus, ico, decimate_to,
                         join, link, activate, duplicate)


def Q(x, y, z):
    return Euler((math.radians(x), math.radians(y), math.radians(z))).to_quaternion()


V = Vector
NECK = V((0, -1.5, 2.55))
JAW_HINGE = V((0, -1.85, 2.74))
JAW_OPEN = math.radians(24)
SHOULDER = V((0.55, -0.5, 2.0))
ELBOW = V((1.45, -0.2, 3.1))
WRIST = V((2.35, 0.2, 3.95))
TIPS = [V(p) for p in ((3.95, 0.6, 3.8), (4.25, 0.9, 2.8), (3.65, 1.15, 1.85), (2.55, 1.05, 1.35))]
ROOT_BACK = V((0.62, 0.55, 1.85))
HALO_C = V((0, 0.0, 4.25))
HALO_R = 1.15
CORE = V((0, -1.35, 1.6))
EYES = V((0, -2.4, 3.12))
TAIL = [V(p) for p in ((0, 1.45, 1.42), (0, 2.0, 1.22), (0.2, 2.45, 0.95), (0.6, 2.85, 0.62), (1.05, 2.95, 0.42),
                       (1.45, 2.75, 0.3))]
FRONT_LEG = (V((0.6, -0.8, 1.4)), V((0.62, -1.08, 0.25)))
HIND_LEG = (V((0.58, 1.0, 1.2)), V((0.62, 1.05, 0.25)))


def jaw_q():
    return Euler((JAW_OPEN, 0, 0)).to_quaternion()


def jaw_rot(p):
    return JAW_HINGE + jaw_q() @ (V(p) - JAW_HINGE)


def mx(p, s):
    return V((p[0] * s, p[1], p[2]))


HEAD_SCALE = 1.35  # voxel models need a big head for the face to read


def hs(p):
    """Head-group point after the head is scaled up about the neck joint."""
    return NECK + (V(p) - NECK) * HEAD_SCALE



# ------------------------------------------------------------------ skeleton
def bone_list():
    b = [("Root", V((0, 0, 0)), V((0, 0, 0.4)), None),
         ("Hips", V((0, 1.1, 1.38)), V((0, 0.05, 1.45)), "Root"),
         ("Chest", V((0, 0.05, 1.45)), V((0, -0.85, 1.6)), "Hips"),
         ("Neck1", V((0, -0.85, 1.6)), V((0, -1.25, 2.2)), "Chest"),
         ("Neck2", V((0, -1.25, 2.2)), NECK, "Neck1"),
         ("Head", NECK, hs((0, -2.3, 3.0)), "Neck2"),
         ("Jaw", hs(JAW_HINGE), hs(jaw_rot((0, -2.75, 2.6))), "Head"),
         ("Halo", HALO_C, HALO_C + V((0, 0.4, 0)), "Chest")]
    parent = "Hips"
    for i in range(len(TAIL) - 1):
        b.append((f"Tail{i + 1}", TAIL[i], TAIL[i + 1], parent))
        parent = f"Tail{i + 1}"
    for s, side in ((1, "L"), (-1, "R")):
        b.append((f"FrontLeg_{side}", mx(FRONT_LEG[0], s), mx(FRONT_LEG[1], s), "Chest"))
        b.append((f"HindLeg_{side}", mx(HIND_LEG[0], s), mx(HIND_LEG[1], s), "Hips"))
        b.append((f"WingArm_{side}", mx(SHOULDER, s), mx(ELBOW, s), "Chest"))
        b.append((f"WingFore_{side}", mx(ELBOW, s), mx(WRIST, s), f"WingArm_{side}"))
        for i, t in enumerate(TIPS):
            b.append((f"WingFinger{i + 1}_{side}", mx(WRIST, s), mx(t, s), f"WingFore_{side}"))
    return b


def build_armature():
    data = bpy.data.armatures.new("EclipseRig")
    arm = link(bpy.data.objects.new("EclipseRig", data))
    activate(arm)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = data.edit_bones
    for name, h, t, parent in bone_list():
        e = eb.new(name)
        e.head, e.tail, e.roll = h, t, 0.0
        e.use_deform = name != "Root"  # Roblox: no influences on the root joint
        if parent:
            e.parent = eb[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def _seg_dist(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    d = P - (a[None] + t[:, None] * ab[None])
    return np.sqrt((d * d).sum(1))


def nearest_bone(p, names):
    best, bd = names[0], 1e9
    segs = {n: (np.array(h), np.array(t)) for n, h, t, _ in bone_list()}
    for n in names:
        a, b = segs[n]
        d = _seg_dist(np.array([tuple(p)]), a, b)[0]
        if d < bd:
            best, bd = n, d
    return best


def weight_rigid(ob, bone):
    vg = ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    return ob


def weight_blend(ob, names, power=4.0, top=3, soft=0.06):
    """Distance-to-bone weights: smooth bends at joints, max `top` (<= 4) influences per vertex."""
    segs = {n: (np.array(h), np.array(t)) for n, h, t, _ in bone_list()}
    n = len(ob.data.vertices)
    co = np.empty(n * 3)
    ob.data.vertices.foreach_get("co", co)
    P = co.reshape(n, 3)
    D = np.stack([_seg_dist(P, *segs[b]) for b in names], 1)
    W = 1.0 / (D + soft) ** power
    if W.shape[1] > top:
        cut = np.sort(W, 1)[:, -top][:, None]
        W = np.where(W >= cut, W, 0.0)
    W /= W.sum(1, keepdims=True)
    for j, b in enumerate(names):
        vg = ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)
        for i in np.nonzero(W[:, j] > 0.01)[0]:
            vg.add([int(i)], float(W[i, j]), "REPLACE")
    return ob


def bind(ob, arm):
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = arm
    ob.parent = arm
    return ob


SPINE_BONES = ["Neck1", "Neck2", "Chest", "Hips", "Tail1", "Tail2", "Tail3", "Tail4", "Tail5"]
BODY_BONES = SPINE_BONES + ["FrontLeg_L", "FrontLeg_R", "HindLeg_L", "HindLeg_R"]


def wing_bones(side):
    return [f"WingArm_{side}", f"WingFore_{side}"] + [f"WingFinger{i + 1}_{side}" for i in range(len(TIPS))]


# ------------------------------------------------------------------ geometry
def build_body():
    mb = MB("Body_Body")
    mb.ellipsoid((0, -0.7, 1.55), 0.95, (0.85, 1.0, 0.9))       # chest
    mb.ellipsoid((0, 0.35, 1.45), 0.85, (0.8, 1.15, 0.78))      # belly
    mb.ellipsoid((0, 1.05, 1.38), 0.7, (0.85, 0.9, 0.8))        # hips
    for s in (1, -1):
        mb.ellipsoid((0.55 * s, -0.75, 1.4), 0.55, (0.8, 1.0, 1.0))         # shoulder
        mb.capsule((0.6 * s, -0.85, 1.15), (0.62 * s, -1.05, 0.38), 0.38)  # foreleg
        mb.ellipsoid((0.62 * s, -1.15, 0.2), 0.42, (1.0, 1.3, 0.55))       # front paw
        mb.ellipsoid((0.55 * s, 1.0, 1.12), 0.62, (0.8, 1.1, 1.0))         # haunch
        mb.capsule((0.6 * s, 1.12, 0.85), (0.62 * s, 1.2, 0.4), 0.34)     # hind shin
        mb.ellipsoid((0.62 * s, 1.05, 0.2), 0.4, (1.0, 1.3, 0.55))        # hind paw
    mb.chain([(0, -1.0, 1.9), (0, -1.35, 2.3), (0, -1.6, 2.6)], [0.55, 0.46, 0.42])
    mb.chain(TAIL, [0.42, 0.35, 0.28, 0.21, 0.14, 0.08])
    return mb.build(2400)


def build_head():
    mb = MB("Head_Skull", rscale=1.28)
    mb.ellipsoid((0, -1.95, 3.0), 0.72, (1.0, 1.0, 0.85))       # cranium
    mb.ellipsoid((0, -2.6, 2.92), 0.5, (0.82, 1.35, 0.58))      # snout
    mb.ellipsoid((0, -3.05, 2.95), 0.3, (0.9, 0.8, 0.62))       # nose
    for s in (1, -1):
        mb.ellipsoid((0.3 * s, -2.25, 3.28), 0.27, (1.35, 0.9, 0.5), rot=Q(0, -18 * s, 12 * s))  # brow
        mb.ellipsoid((0.55 * s, -1.85, 2.82), 0.33, (0.8, 1.0, 0.8))                             # cheek
    mb.ball((0, -1.62, 2.62), 0.42)                              # blends into the neck
    mb.ellipsoid((0, -2.55, 2.7), 0.5, (0.62, 1.3, 0.32), neg=True)  # mouth cavity
    return mb.build(1900, voxel=0.02)


def build_jaw():
    mb = MB("Jaw_Jaw", rscale=1.3)
    q = jaw_q()
    mb.ellipsoid(jaw_rot((0, -2.4, 2.55)), 0.45, (0.72, 1.3, 0.36), rot=q)
    mb.ellipsoid(jaw_rot((0, -2.95, 2.57)), 0.27, (0.8, 0.75, 0.42), rot=q)
    mb.ellipsoid(jaw_rot((0, -2.42, 2.7)), 0.38, (0.55, 1.15, 0.25), rot=q, neg=True)  # tongue trough
    return mb.build(700, voxel=0.02)


def build_horns():
    parts = []
    for s in (1, -1):
        parts.append(tube("Horn", [mx(p, s) for p in ((0.32, -1.85, 3.45), (0.48, -1.55, 3.85), (0.56, -1.1, 4.12),
                                                      (0.5, -0.7, 4.14), (0.42, -0.45, 4.0))],
                          [0.23, 0.18, 0.12, 0.06, 0.008]))
        parts.append(tube("HornSide", [mx(p, s) for p in ((0.55, -1.75, 3.2), (0.85, -1.5, 3.35), (1.05, -1.15, 3.35),
                                                          (1.15, -0.9, 3.2))], [0.15, 0.11, 0.06, 0.008]))
        parts.append(curved_spike("Frill", mx((0.6, -1.95, 2.75), s), (s, 0.7, -0.1), 0.42, 0.1, curl=(0, 0.4, 0),
                                  flat=0.3))
        parts.append(curved_spike("Frill", mx((0.62, -1.7, 2.98), s), (s, 0.8, 0.35), 0.48, 0.11,
                                  curl=(0, 0.4, 0.1), flat=0.3))
    parts.append(curved_spike("NoseHorn", (0, -2.95, 3.18), (0, -0.3, 1), 0.32, 0.09, curl=(0, 0.6, 0), flat=0.7))
    return join("Head_Horns", parts)


def build_spines(body_hi):
    spikes = []
    for y, L in zip((-1.3, -1.05, -0.7, -0.3, 0.1, 0.5, 0.9, 1.3), (0.48, 0.56, 0.66, 0.72, 0.72, 0.66, 0.58, 0.5)):
        p, n = surface_point(body_hi, (0, y, 6), (0, 0, -1))
        base = p - n * 0.06
        sp = spike3("Spine", base, n + V((0, 0.55, 0)), L, L * 0.38, squash=0.45)
        spikes.append(weight_rigid(sp, nearest_bone(base, SPINE_BONES)))
    for i in range(len(TAIL) - 2):
        mid = (TAIL[i] + TAIL[i + 1]) / 2
        p, n = surface_point(body_hi, (mid.x, mid.y, 6), (0, 0, -1))
        L = 0.44 - i * 0.07
        along = (TAIL[i + 1] - TAIL[i]).normalized()
        sp = spike3("TailSpine", p - n * 0.05, n + along * 0.6, L, L * 0.34, squash=0.4)
        spikes.append(weight_rigid(sp, f"Tail{i + 1}"))
    tip_dir = (TAIL[-1] - TAIL[-2]).normalized()
    blade = spike3("TailBlade", TAIL[-1] - tip_dir * 0.1, tip_dir + V((0, 0, 0.25)), 0.6, 0.24, squash=0.3)
    spikes.append(weight_rigid(blade, "Tail5"))
    return join("Body_Spines", spikes)


def build_claws():
    claws = []
    for s, side in ((1, "L"), (-1, "R")):
        for y, bone in ((-1.52, f"FrontLeg_{side}"), (0.68, f"HindLeg_{side}")):
            px = 0.62
            for dx in (-0.15, 0, 0.15):
                c = curved_spike("Claw", ((px + dx) * s, y, 0.14), (0, -1, -0.25), 0.27, 0.075, curl=(0, 0, -0.5),
                                 flat=0.8)
                claws.append(weight_rigid(c, bone))
    return join("Body_Claws", claws)


def build_teeth():
    upper, lower = [], []
    q = jaw_q()
    for s in (1, -1):
        for i, t in enumerate(np.linspace(0, 1, 6)):
            y = -2.12 - t * 0.85
            L = 0.2 + (0.1 if i == 4 else 0)
            upper.append(spike3("Tooth", ((0.34 - 0.14 * t) * s, y, 2.78), (0, 0, -1), L, 0.055))
        for i, t in enumerate(np.linspace(0, 1, 5)):
            base = jaw_rot(((0.27 - 0.1 * t) * s, -2.15 - t * 0.75, 2.6))
            L = 0.17 + (0.08 if i == 3 else 0)
            lower.append(spike3("LowTooth", base, q @ V((0, 0, 1)), L, 0.05))
        upper.append(spike3("Incisor", (0.1 * s, -3.02, 2.76), (0, 0, -1), 0.12, 0.04))
    return join("Head_Teeth", upper), join("Jaw_Teeth", lower)


EYE_SCALE = 1.35
EYE_OUTLINE = [(-0.24, -0.02), (-0.09, -0.11), (0.08, -0.1), (0.21, -0.02), (0.26, 0.07), (0.13, 0.11),
               (-0.02, 0.08), (-0.15, 0.03)]


def build_eyes(head):
    rim, iris, pupil, shine = [], [], [], []
    for s in (1, -1):
        out = V((0.62 * s, -0.72, 0.2)).normalized()
        guess = V((0.4 * s, -2.35, 3.12))
        p, n = surface_point(head, guess + out * 2, -out)
        n = (n + out).normalized()
        u = V((0, 0, 1)).cross(n).normalized()
        flip = s < 0  # keep +a pointing toward the back of the head on both sides

        def shape(pts, k=1.0, dx=0.0, dy=0.0):
            k, dx, dy = k * EYE_SCALE, dx * EYE_SCALE, dy * EYE_SCALE
            return [((-a if flip else a) * k + (-dx if flip else dx), b * k + dy) for a, b in pts]
        rim.append(decal("EyeRim", shape(EYE_OUTLINE, 1.28), p, n, u, head, 0.006))
        iris.append(decal("Iris", shape(EYE_OUTLINE, 0.86), p, n, u, head, 0.016))
        pupil.append(decal("Pupil", shape([(0.0, 0.09), (0.03, 0.0), (0.0, -0.09), (-0.03, 0.0)], 1.0, 0.03), p, n, u,
                           head, 0.026, subdiv=1))
        shine.append(decal("Shine", shape([(0.0, 0.03), (0.03, 0.0), (0.0, -0.03), (-0.03, 0.0)], 1.0, 0.09, 0.035), p,
                           n, u, head, 0.034, subdiv=1))
    return (join("Head_EyeRim", rim), join("Head_Glow_Eyes", iris), join("Head_Pupil", pupil),
            join("Head_Shine", shine))


def build_core(body):
    p, n = surface_point(body, (0, -4, CORE.z), (0, 1, 0))
    gem = ico("Body_Glow_Core", p + n * 0.03, 0.2, scale=(1.0, 0.5, 1.25), subdiv=1)
    return gem


def build_wing():
    """Left wing (+X): membrane (low + dense copy for painting), bones, glowing veins, wrist claw."""
    poly = [SHOULDER, ELBOW, WRIST, TIPS[0]]
    for a, b in zip(TIPS, TIPS[1:] + [ROOT_BACK]):
        mid = (a + b) / 2
        pull = (WRIST - mid) * 0.28 if b is not ROOT_BACK else (ELBOW - mid) * 0.18
        poly += [mid + pull, b]

    def cup(co):  # billow the membrane backwards between the bones
        d = min((co - ELBOW).length, (co - WRIST).length)
        return V((0, 0.2 * math.sin(min(1.0, d / 1.7) * math.pi * 0.5), 0))
    membrane = sheet("WingL_Membrane", poly, thickness=0.04, subdiv=1, cup=cup)
    dense = sheet("WingL_Membrane_HI", poly, thickness=0.04, subdiv=5, cup=cup)
    bones = [tube("Arm", [SHOULDER, ELBOW, WRIST], [0.15, 0.11, 0.08])]
    veins = []
    for t in TIPS:
        bones.append(tube("Finger", [WRIST, WRIST + (t - WRIST) * 0.5 + V((0, 0.05, 0)), t], [0.07, 0.045, 0.012]))
        veins.append(tube("Vein", [WRIST + (t - WRIST) * 0.1 + V((0, -0.06, 0)),
                                   WRIST + (t - WRIST) * 0.55 + V((0, -0.045, 0)),
                                   WRIST + (t - WRIST) * 0.9 + V((0, -0.02, 0))], [0.032, 0.022, 0.008]))
    claw = curved_spike("WingL_Claw", WRIST, (0.2, -0.4, 1), 0.42, 0.085, curl=(0.3, 0.4, 0), flat=0.75)
    return membrane, dense, join("WingL_Bones", bones), join("WingL_Glow_Veins", veins), claw


def build_halo():
    ring = [torus("HaloRim", HALO_C, HALO_R, 0.07, rot=(math.radians(90), 0, 0), maj=48, mnr=6)]
    for i in range(24):
        a = i / 24 * math.tau
        d = V((math.cos(a), 0, math.sin(a)))
        L = 0.85 if i % 6 == 0 else 0.6 if i % 2 == 0 else 0.32
        ring.append(spike3("Ray", HALO_C + d * (HALO_R + 0.02), d, L, 0.09 if i % 2 == 0 else 0.06, squash=0.35))
    band = torus("Halo_Band", HALO_C, HALO_R - 0.13, 0.06, rot=(math.radians(90), 0, 0), maj=48, mnr=6)
    return join("Halo_Glow_Ring", ring), band


def build_dragon():
    """Returns (parts, dense_copies, armature). Dense copies are painted and baked, then deleted."""
    arm = build_armature()
    body, body_hi = build_body()
    head, head_hi = build_head()
    jaw, jaw_hi = build_jaw()
    parts = {"Body_Body": body, "Head_Skull": head, "Jaw_Jaw": jaw}
    dense = {"Body_Body": body_hi, "Head_Skull": head_hi, "Jaw_Jaw": jaw_hi}
    parts["Head_Horns"] = build_horns()
    parts["Body_Spines"] = build_spines(body_hi)
    parts["Body_Claws"] = build_claws()
    parts["Head_Teeth"], parts["Jaw_Teeth"] = build_teeth()
    parts["Head_EyeRim"], parts["Head_Glow_Eyes"], parts["Head_Pupil"], parts["Head_Shine"] = build_eyes(head)
    parts["Body_Glow_Core"] = build_core(body)
    mem, mem_hi, bones, veins, claw = build_wing()
    parts.update({"WingL_Membrane": mem, "WingL_Bones": bones, "WingL_Glow_Veins": veins, "WingL_Claw": claw})
    dense["WingL_Membrane"] = mem_hi
    for k in ("Membrane", "Bones", "Glow_Veins", "Claw"):
        parts["WingR_" + k] = mirror_copy(parts["WingL_" + k], "WingR_" + k)
    dense["WingR_Membrane"] = mirror_copy(mem_hi, "WingR_Membrane_HI")
    parts["Halo_Glow_Ring"], parts["Halo_Band"] = build_halo()
    for name, ob in parts.items():
        ob.name = ob.data.name = name
        budget = BUDGET.get(name.replace("WingR_", "WingL_"))
        if budget:
            decimate_to(ob, budget)
    return parts, dense, arm


# Low-poly budgets for the small parts (big ones are set in their MB.build calls).
BUDGET = {"Head_Horns": 1100, "Body_Claws": 700, "WingL_Bones": 800, "WingL_Glow_Veins": 260, "WingL_Claw": 120,
          "Halo_Glow_Ring": 700, "Halo_Band": 300, "Head_EyeRim": 300, "Head_Glow_Eyes": 300}


def skin_dragon(parts, arm):
    for name, ob in parts.items():
        if name in ("Body_Spines", "Body_Claws"):
            weight_blend(ob, BODY_BONES, power=4, top=3)  # follow the body skin they sit on
        elif name == "Body_Body":
            weight_blend(ob, BODY_BONES, power=4, top=3)
        elif name.startswith("Head_"):
            weight_rigid(ob, "Head")
        elif name.startswith("Jaw_"):
            weight_rigid(ob, "Jaw")
        elif name.startswith("Halo_"):
            weight_rigid(ob, "Halo")
        elif name == "Body_Glow_Core":
            weight_rigid(ob, "Chest")
        elif name.startswith("WingL_") or name.startswith("WingR_"):
            weight_blend(ob, wing_bones(name[4]), power=3, top=3, soft=0.1)
        bind(ob, arm)


def pivots():
    return {"Head": NECK, "Jaw": hs(JAW_HINGE), "WingL": SHOULDER, "WingR": mx(SHOULDER, -1), "Halo": HALO_C,
            "Core": CORE, "Eyes": hs(EYES)}
