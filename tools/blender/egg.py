"""Eclipse Egg: faceted low-poly shell (painted texture) + gold filigree, black-sun emblem, glowing cracks."""
import math, random
from mathutils import Vector

import bpy
from eclipse_lib import tube, curved_spike, spike3, surface_point, torus, join, apply_xform, facet, decimate_to

H = 3.0          # egg height (studs at import scale 1)
W = 1.15         # max radius
BASE_Z = 0.42    # egg bottom sits in the talon cradle


def radius_at(t):
    """Egg profile, t in [0,1] bottom->top: round bottom, fuller low belly, tapered top."""
    u = 2 * t - 1
    r = math.sqrt(max(0.0, 1 - u * u))
    return W * r * (1 - 0.2 * t) * (1 + 0.06 * (1 - t))


def egg_point(t, a, push=0.0):
    r = radius_at(t) + push
    return Vector((math.cos(a) * r, math.sin(a) * r, BASE_Z + t * H))


def shell(name, seg, rings):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=rings, radius=1.0)
    ob = bpy.context.active_object
    ob.name = name
    for v in ob.data.vertices:
        t = (v.co.z + 1) / 2
        a = math.atan2(v.co.y, v.co.x)
        on_axis = abs(v.co.x) + abs(v.co.y) < 1e-6
        r = 0.0 if on_axis else radius_at(t)
        v.co = Vector((math.cos(a) * r, math.sin(a) * r, BASE_Z + t * H))
    return facet(ob)


def build_bands():
    parts = []
    ring = [egg_point(0.42 + 0.03 * math.sin(i / 48 * math.tau * 6), i / 48 * math.tau, 0.03) for i in range(49)]
    parts.append(tube("Band", ring, [0.07] * len(ring), subdiv=0))
    for k in range(4):
        a0 = k / 4 * math.tau + math.pi / 4
        rib = [egg_point(t, a0 + 0.06 * math.sin(t * 9), 0.025) for t in [0.12 + i * 0.075 for i in range(11)]]
        parts.append(tube("Rib", rib, [0.04 + 0.015 * math.sin(i / 10 * math.pi) for i in range(11)], subdiv=0))
    cap = [egg_point(0.9, i / 32 * math.tau, 0.02) for i in range(33)]
    parts.append(tube("Cap", cap, [0.045] * len(cap), subdiv=0))
    for k in range(5):
        a = k / 5 * math.tau + math.pi / 2
        p = egg_point(0.93, a, -0.02)
        out = Vector((math.cos(a), math.sin(a), 0))
        parts.append(spike3("Crown", p, out * 0.35 + Vector((0, 0, 1)), 0.38, 0.1))
    return parts


def build_emblem(shell_ob):
    p, n = surface_point(shell_ob, (0, -4, BASE_Z + 0.6 * H), (0, 1, 0))
    rot = Vector((0, 0, 1)).rotation_difference(n).to_euler()
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.36, depth=0.08, location=p + n * 0.03, rotation=rot)
    disc = bpy.context.active_object
    disc.name = "Egg_Emblem"
    apply_xform(disc)
    facet(disc)
    gold = [torus("EmRing", p + n * 0.05, 0.4, 0.045, rot=tuple(rot), maj=24, mnr=4)]
    tu = n.cross(Vector((0, 0, 1))).normalized()
    tv = n.cross(tu).normalized() * -1
    for i in range(12):
        a = i / 12 * math.tau
        d = tu * math.cos(a) + tv * math.sin(a)
        L = 0.32 if i % 2 == 0 else 0.18
        gold.append(spike3("EmRay", p + n * 0.04 + d * 0.42, d, L, 0.07, squash=0.35))
    corona = torus("Egg_Glow_Corona", p + n * 0.06, 0.33, 0.028, rot=tuple(rot), maj=24, mnr=4)
    return disc, gold, corona


def build_cracks(seed=7):
    rng = random.Random(seed)
    lines = []
    for k in range(7):
        a = -math.pi / 2 + (k - 3) * 0.42 + rng.uniform(-0.1, 0.1)
        t = 0.6 + rng.uniform(-0.05, 0.05)
        pts = []
        da = (k - 3) * 0.05
        dt = rng.choice((-1, 1)) * rng.uniform(0.02, 0.05)
        for _ in range(9):
            pts.append(egg_point(t, a, 0.012))
            a += da + rng.uniform(-0.12, 0.12) + (0.16 if k > 3 else -0.16 if k < 3 else 0)
            t = min(0.88, max(0.14, t + dt + rng.uniform(-0.035, 0.035) + (0.04 if k == 3 else 0)))
        lines.append(pts)
    tubes = [tube("Crack", pts, [0.02 * (1 - i / len(pts)) + 0.007 for i in range(len(pts))], subdiv=0)
             for pts in lines]
    return join("Egg_Glow_Cracks", tubes), [p for pts in lines for p in pts]


def build_talons():
    talons = []
    for k in range(5):
        a = k / 5 * math.tau + math.pi / 2 + math.pi / 5
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-math.sin(a), math.cos(a), 0))
        base = out * 0.95 + Vector((0, 0, 0.3))
        knuckle = out * 1.38 + Vector((0, 0, 0.62))
        talons.append(tube("Talon", [base, knuckle, egg_point(0.2, a, 0.16), egg_point(0.32, a, 0.05),
                                     egg_point(0.4, a + 0.04, -0.02)], [0.2, 0.17, 0.12, 0.07, 0.006]))
        for s in (1, -1):
            talons.append(spike3("Spur", knuckle + side * 0.08 * s, out + Vector((0, 0, 0.6)), 0.24, 0.07))
    bpy.ops.mesh.primitive_cylinder_add(vertices=9, radius=1.3, depth=0.5, location=(0, 0, 0.25))
    rock = bpy.context.active_object
    rock.name = "Egg_Base"
    rng = random.Random(3)
    for v in rock.data.vertices:
        v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.4, 0.4))) * 0.07
    facet(rock)
    return join("Egg_Gold_Talons", talons), rock


def build_egg():
    """Returns (parts, dense_copies, crack_points)."""
    low = shell("Egg_Shell", 18, 12)
    hi = shell("Egg_Shell_HI", 160, 80)
    disc, emblem_gold, corona = build_emblem(low)
    cracks, crack_pts = build_cracks()
    talons, rock = build_talons()
    parts = {
        "Egg_Shell": low,
        "Egg_Gold_Bands": join("Egg_Gold_Bands", build_bands() + emblem_gold),
        "Egg_Emblem": disc,
        "Egg_Glow_Corona": corona,
        "Egg_Glow_Cracks": cracks,
        "Egg_Gold_Talons": talons,
        "Egg_Base": rock,
    }
    for name, ob in parts.items():
        ob.name = ob.data.name = name
    decimate_to(parts["Egg_Gold_Bands"], 2000)
    decimate_to(parts["Egg_Glow_Cracks"], 1200)
    decimate_to(parts["Egg_Gold_Talons"], 1200)
    return parts, {"Egg_Shell": hi}, crack_pts
