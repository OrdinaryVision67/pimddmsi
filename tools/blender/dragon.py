"""Eclipse Requiem Dragon geometry. Imported by eclipse_models.py."""
import math
from mathutils import Vector, Quaternion, Euler, Matrix

from eclipse_lib import (MB, tube, curved_spike, sheet, mirror_copy, surface_point, uv_sphere, torus,
                         join, apply_xform, decimate_to, smooth_shade)

# Key landmarks (Blender space, facing -Y). Shared with the rig/pivot export.
HEAD_C = Vector((0, -0.62, 3.12))
JAW_HINGE = Vector((0, -0.42, 2.86))
SHOULDER = Vector((0.5, 0.32, 2.2))
HALO_C = Vector((0, 0.78, 3.95))
HALO_R = 1.0
NECK = Vector((0, -0.4, 2.72))   # head group scales about this point (chibi proportions)
HEAD_SCALE = 1.3
HEAD_GROUP = ("Head_", "Jaw_")
BUDGET = {
    "Body_Body": 7000, "Head_Skull": 5000, "Jaw_Jaw": 1800, "Head_Horns": 2600, "Body_Spines": 2200,
    "Body_Claws": 1600, "Head_Teeth": 900, "Jaw_Teeth": 600, "Head_Glow_Eyes": 700, "Jaw_Glow_Maw": 300,
    "Body_Glow_Core": 700, "WingL_Membrane": 1600, "WingL_Bones": 2200, "WingL_Glow_Veins": 500,
    "Halo_Glow_Ring": 2600, "Halo_Band": 600,
}


def build_body():
    mb = MB("Body", rscale=1.38)
    # torso: heavy chest, sitting upright, leaning slightly forward
    mb.ellipsoid((0, 0.3, 0.9), 0.95, (0.9, 0.85, 0.75))
    mb.ellipsoid((0, -0.05, 1.55), 0.95, (0.78, 0.72, 0.95), rot=Euler((math.radians(-14), 0, 0)).to_quaternion())
    mb.ball((0, -0.32, 2.0), 0.72)
    mb.capsule((0, -0.22, 2.25), (0, -0.48, 2.78), 0.5)
    # haunches + hind feet
    for s in (1, -1):
        mb.ellipsoid((0.62 * s, 0.18, 0.62), 0.72, (0.75, 1.0, 0.85))
        mb.ellipsoid((0.7 * s, -0.42, 0.16), 0.46, (0.8, 1.25, 0.42))
        # front legs: shoulder, forearm, paw
        mb.ball((0.46 * s, -0.36, 1.86), 0.42)
        mb.capsule((0.44 * s, -0.46, 1.7), (0.47 * s, -0.66, 0.4), 0.32)
        mb.ellipsoid((0.5 * s, -0.8, 0.16), 0.36, (0.9, 1.2, 0.5))
    # tail curling round to the front
    mb.chain([(0, 0.8, 0.55), (0.55, 1.2, 0.32), (1.18, 0.9, 0.2), (1.4, 0.12, 0.15), (1.1, -0.55, 0.13),
              (0.62, -0.98, 0.13)], [0.42, 0.34, 0.27, 0.21, 0.16, 0.11])
    return mb.build(voxel=0.028, target_tris=9000)


def build_head():
    mb = MB("Head", rscale=1.28)
    mb.ellipsoid((0, -0.5, 3.16), 0.78, (0.95, 0.95, 0.85))           # cranium
    mb.ellipsoid((0, -1.12, 3.05), 0.6, (0.72, 1.25, 0.58))           # snout
    mb.ellipsoid((0, -1.58, 3.07), 0.36, (0.8, 0.8, 0.62))            # nose tip
    for s in (1, -1):
        mb.ellipsoid((0.3 * s, -0.98, 3.34), 0.3, (1.25, 0.9, 0.55),  # heavy brow
                     rot=Euler((0, math.radians(-18 * s), math.radians(12 * s))).to_quaternion())
        mb.ellipsoid((0.46 * s, -0.68, 2.98), 0.34, (0.8, 1.0, 0.8))  # cheeks
    mb.ellipsoid((0, -1.12, 2.82), 0.5, (0.6, 1.2, 0.35), neg=True)   # mouth cavity (upper)
    return mb.build(voxel=0.022, target_tris=6000)


def build_jaw():
    mb = MB("Jaw", rscale=1.3)
    # hangs open ~18 degrees: menacing at rest, opens further on the roar
    open_q = Euler((math.radians(16), 0, 0)).to_quaternion()
    def rot(p):
        return JAW_HINGE + open_q @ (Vector(p) - JAW_HINGE)
    mb.ellipsoid(rot((0, -0.92, 2.78)), 0.55, (0.62, 1.25, 0.36), rot=open_q)
    mb.ellipsoid(rot((0, -1.42, 2.8)), 0.32, (0.7, 0.8, 0.4), rot=open_q)
    mb.ellipsoid(rot((0, -1.0, 2.9)), 0.42, (0.5, 1.1, 0.3), rot=open_q, neg=True)  # tongue trough
    jaw = mb.build(voxel=0.02, target_tris=2500)
    return jaw, rot


def build_horns(head):
    parts = []
    for s in (1, -1):
        parts.append(tube("Horn", [(0.3 * s, -0.55, 3.62), (0.5 * s, -0.28, 3.98), (0.64 * s, 0.12, 4.22),
                                   (0.66 * s, 0.55, 4.18), (0.58 * s, 0.86, 3.98)],
                          [0.2, 0.15, 0.1, 0.055, 0.008]))
        parts.append(tube("HornMid", [(0.55 * s, -0.5, 3.4), (0.9 * s, -0.32, 3.52), (1.18 * s, -0.04, 3.5),
                                      (1.32 * s, 0.25, 3.36)], [0.13, 0.09, 0.05, 0.006]))
        parts.append(tube("HornLow", [(0.58 * s, -0.62, 3.05), (0.86 * s, -0.48, 2.98), (1.04 * s, -0.25, 2.86)],
                          [0.09, 0.06, 0.005]))
        # jaw-line spikes
        for i, (y, z) in enumerate(((-0.55, 2.75), (-0.8, 2.68))):
            parts.append(curved_spike("Cheek", (0.5 * s, y, z), (s, 0.45, -0.25), 0.28 - i * 0.07, 0.06,
                                      curl=(0, 0.6, 0), flat=0.6))
    parts.append(curved_spike("Nose", (0, -1.66, 3.2), (0, -0.35, 1), 0.32, 0.08, curl=(0, 0.8, 0), flat=0.7))
    return parts


def build_spines():
    pts = [((0, -0.15, 3.62), (0, 0.5, 1)), ((0, 0.0, 2.72), (0, 1, 0.55)), ((0, 0.16, 2.38), (0, 1, 0.45)),
           ((0, 0.35, 2.02), (0, 1, 0.3)), ((0, 0.55, 1.66), (0, 1, 0.2)), ((0, 0.72, 1.3), (0, 1, 0.1)),
           ((0, 0.92, 0.88), (0, 1, 0.2)), ((0.45, 1.45, 0.62), (0.3, 1, 0.8)), ((1.12, 1.2, 0.45), (0.8, 0.4, 0.8)),
           ((1.48, 0.45, 0.34), (1, 0, 0.8)), ((1.38, -0.32, 0.28), (0.8, -0.5, 0.8))]
    sizes = [0.42, 0.52, 0.62, 0.72, 0.72, 0.64, 0.54, 0.46, 0.4, 0.34, 0.28]
    return [curved_spike("Spine", p, d, L, L * 0.42, curl=(0, 0.45, 0.1), flat=0.3) for (p, d), L in zip(pts, sizes)]


def build_tail_blade():
    tip = Vector((0.62, -0.98, 0.13))
    blade = tube("TailBlade", [tip + Vector((0.06, 0.1, 0)), tip + Vector((-0.2, -0.22, 0.05)),
                               tip + Vector((-0.55, -0.42, 0.1)), tip + Vector((-0.95, -0.48, 0.12))],
                 [0.16, 0.24, 0.16, 0.005], flat=0.22)
    return blade


def build_claws(jaw_rot):
    claws, teeth = [], []
    for s in (1, -1):
        for fx, fy in ((0.7, -0.42), (0.5, -0.8)):  # hind foot, front paw
            for dx in (-0.16, 0, 0.16):
                base = (s * (fx + dx), fy - (0.38 if fy < -0.6 else 0.48), 0.13)
                claws.append(curved_spike("Claw", base, (0, -1, -0.15), 0.2, 0.065, curl=(0, 0, -0.5), flat=0.75))
        # upper fangs
        for i, (x, y, L) in enumerate(((0.34, -1.05, 0.24), (0.3, -1.3, 0.3), (0.2, -1.55, 0.22))):
            teeth.append(curved_spike("Fang", (x * s, y, 2.86), (0, -0.1, -1), L, 0.055, curl=(0, 0.25, 0)))
        # lower fangs (follow the open jaw)
        for x, y, L in ((0.3, -1.0, 0.18), (0.24, -1.35, 0.24)):
            base = jaw_rot((x * s, y, 2.86))
            teeth.append(curved_spike("LowFang", base, (0, 0.15, 1), L, 0.045, curl=(0, 0.2, 0)))
    return claws, teeth


def build_eyes(head):
    eyes = []
    for s in (1, -1):
        p, n = surface_point(head, (0.33 * s, -2.5, 3.24), (0, 1, 0), offset=-0.02)
        eye = uv_sphere("Eye", p, 0.15, scale=(1.75, 0.5, 0.6), rot=(0, math.radians(-26 * s), math.radians(14 * s)))
        eyes.append(eye)
    # nostrils + throat fire
    for s in (1, -1):
        p, _ = surface_point(head, (0.12 * s, -2.5, 3.14), (0, 1, 0), offset=-0.015)
        eyes.append(uv_sphere("Nostril", p, 0.045, scale=(1.3, 0.6, 0.8)))
    return eyes


def build_maw(jaw_rot):
    return uv_sphere("Maw", (0, -1.08, 2.8), 0.22, scale=(1.0, 1.8, 0.7))


def build_core(body):
    p, n = surface_point(body, (0, -3, 1.82), (0, 1, 0), offset=0.0)
    ring = torus("CoreRing", p + Vector((0, -0.02, 0)), 0.22, 0.045, rot=(math.radians(90 - 14), 0, 0), maj=48, mnr=8)
    crescent = uv_sphere("CoreFlare", p + Vector((0.06, -0.01, 0.04)), 0.17, scale=(1, 0.25, 1))
    return join("Body_Glow_Core", [ring, crescent])


def build_wing():
    """Left wing (+X). Returns membrane, bones, glow veins, wrist claw."""
    sh, el, wr = Vector(SHOULDER), Vector((1.3, 0.6, 2.95)), Vector((2.15, 0.52, 3.62))
    tips = [Vector((3.3, 0.62, 3.5)), Vector((3.55, 0.78, 2.55)), Vector((3.1, 0.86, 1.62)), Vector((2.2, 0.8, 1.08))]
    root_back = Vector((0.58, 0.5, 1.4))
    outline = [sh, el, wr]
    prev = wr
    for t in tips:
        outline.append(t)
        prev = t
    # scalloped trailing edge between finger tips
    edge = [wr] + tips + [root_back]
    poly = [sh, el, wr, tips[0]]
    for a, b in zip(tips, tips[1:] + [root_back]):
        mid = (a + b) / 2
        pull = (wr - mid) * 0.28 if b is not root_back else (el - mid) * 0.18
        poly += [mid + pull, b]

    def cup(co):  # billow the membrane backwards between the bones
        d = min((co - el).length, (co - wr).length)
        return Vector((0, 0.18 * math.sin(min(1.0, d / 1.6) * math.pi * 0.5), 0))
    membrane = sheet("Membrane", poly, thickness=0.035, subdiv=3, cup=cup)

    bones = [tube("Arm", [sh, el, wr], [0.16, 0.12, 0.09])]
    veins = []
    for t in tips:
        bones.append(tube("Finger", [wr, wr + (t - wr) * 0.5 + Vector((0, 0.05, 0)), t], [0.075, 0.045, 0.012]))
        # glowing vein running down the front face of each finger
        veins.append(tube("Vein", [wr + (t - wr) * 0.08 + Vector((0, -0.07, 0)),
                                   wr + (t - wr) * 0.55 + Vector((0, -0.04, 0)),
                                   wr + (t - wr) * 0.92 + Vector((0, -0.02, 0))], [0.03, 0.022, 0.008], subdiv=1))
    claw = curved_spike("WristClaw", wr, (0.2, -0.4, 1), 0.42, 0.08, curl=(0.3, 0.4, 0), flat=0.7)
    return membrane, bones, veins, claw


def build_halo():
    """Corona ring + rays (glow) with a dark inner band: reads as an eclipse rim from any side,
    without a solid disc facing the camera when the pet follows behind the player."""
    outer = torus("HaloRim", HALO_C, HALO_R, 0.07, rot=(math.radians(90), 0, 0), maj=96, mnr=10)
    band = torus("Halo_Band", HALO_C, HALO_R - 0.13, 0.06, rot=(math.radians(90), 0, 0), maj=96, mnr=10)
    band.scale.y = 0.6
    apply_xform(band)
    rays = []
    for i in range(24):
        a = i / 24 * math.tau
        long = i % 2 == 0
        L = 0.62 if long else 0.32
        if i % 6 == 0:
            L = 0.85
        base = HALO_C + Vector((math.cos(a), 0, math.sin(a))) * (HALO_R + 0.02)
        rays.append(curved_spike("Ray", base, (math.cos(a), 0, math.sin(a)), L, 0.07 if long else 0.05,
                                 flat=0.35, segs=2))
    ring = join("Halo_Glow_Ring", [outer] + rays)
    return band, ring


def build_dragon():
    body = build_body()
    head = build_head()
    jaw, jaw_rot = build_jaw()

    parts = {}
    parts["Body_Body"] = body
    parts["Head_Skull"] = head
    parts["Jaw_Jaw"] = jaw
    parts["Head_Horns"] = join("Head_Horns", build_horns(head))
    parts["Body_Spines"] = join("Body_Spines", build_spines() + [build_tail_blade()])
    claws, teeth = build_claws(jaw_rot)
    parts["Body_Claws"] = join("Body_Claws", claws)
    upper = [t for t in teeth if t.name.startswith("Fang")]
    lower = [t for t in teeth if t.name.startswith("LowFang")]
    parts["Head_Teeth"] = join("Head_Teeth", upper)
    parts["Jaw_Teeth"] = join("Jaw_Teeth", lower)
    parts["Head_Glow_Eyes"] = join("Head_Glow_Eyes", build_eyes(head))
    parts["Jaw_Glow_Maw"] = build_maw(jaw_rot)
    parts["Body_Glow_Core"] = build_core(body)

    membrane, bones, veins, claw = build_wing()
    parts["WingL_Membrane"] = membrane
    parts["WingL_Bones"] = join("WingL_Bones", bones + [claw])
    parts["WingL_Glow_Veins"] = join("WingL_Glow_Veins", veins)
    for k in ("Membrane", "Bones", "Glow_Veins"):
        parts["WingR_" + k] = mirror_copy(parts["WingL_" + k], "WingR_" + k)

    band, ring = build_halo()
    parts["Halo_Band"] = band
    parts["Halo_Glow_Ring"] = ring

    for name, ob in parts.items():
        ob.name = ob.data.name = name
        if name.startswith(HEAD_GROUP):
            ob.data.transform(Matrix.Translation(NECK) @ Matrix.Scale(HEAD_SCALE, 4) @ Matrix.Translation(-NECK))
        budget = BUDGET.get(name.replace("WingR_", "WingL_"))
        if budget:
            decimate_to(ob, budget)
    return parts


def jaw_hinge():
    return NECK + (JAW_HINGE - NECK) * HEAD_SCALE


def head_center():
    return NECK + (HEAD_C - NECK) * HEAD_SCALE
