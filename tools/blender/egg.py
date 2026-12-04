"""Eclipse Egg geometry. Imported by eclipse_models.py."""
import math, random
from mathutils import Vector, Matrix

import bpy
from eclipse_lib import (tube, curved_spike, surface_point, torus, uv_sphere, join, apply_xform, smooth_shade,
                         decimate_to, link, activate)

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


def build_shell():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=72, ring_count=40, radius=1.0)
    ob = bpy.context.active_object
    ob.name = "Egg_Shell"
    for v in ob.data.vertices:
        t = (v.co.z + 1) / 2
        xy = Vector((v.co.x, v.co.y))
        a = math.atan2(xy.y, xy.x)
        r = radius_at(t)
        v.co = Vector((math.cos(a) * r * (xy.length > 1e-6), math.sin(a) * r * (xy.length > 1e-6), BASE_Z + t * H))
    smooth_shade(ob)
    return ob


def build_bands():
    """Gold filigree: equator band with a wave, four meridian ribs, a crown cap."""
    parts = []
    ring = [egg_point(0.42 + 0.025 * math.sin(i / 64 * math.tau * 6), i / 64 * math.tau, 0.02) for i in range(65)]
    parts.append(tube("Band", ring, [0.055] * len(ring), subdiv=1))
    for k in range(4):
        a0 = k / 4 * math.tau + math.pi / 4
        rib = [egg_point(t, a0 + 0.06 * math.sin(t * 9), 0.018) for t in [0.12 + i * 0.05 for i in range(17)]]
        parts.append(tube("Rib", rib, [0.03 + 0.012 * math.sin(i / 16 * math.pi) for i in range(17)], subdiv=1))
    cap = [egg_point(0.9, i / 48 * math.tau, 0.012) for i in range(49)]
    parts.append(tube("Cap", cap, [0.035] * len(cap), subdiv=1))
    # small crown of horns on top
    for k in range(5):
        a = k / 5 * math.tau + math.pi / 2
        p = egg_point(0.93, a, -0.02)
        out = Vector((math.cos(a), math.sin(a), 0))
        parts.append(curved_spike("Crown", p, out * 0.35 + Vector((0, 0, 1)), 0.32, 0.07, curl=(0, 0, 0.1) , flat=0.7))
    return join("Egg_Gold_Bands", parts)


def build_emblem(shell):
    """Black sun with a gold corona on the front (-Y)."""
    p, n = surface_point(shell, (0, -4, BASE_Z + 0.6 * H), (0, 1, 0))
    rot = Vector((0, 0, 1)).rotation_difference(n).to_euler()
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.34, depth=0.06, location=p + n * 0.02, rotation=rot)
    disc = bpy.context.active_object
    disc.name = "Egg_Emblem"
    apply_xform(disc)
    gold = [torus("EmRing", p + n * 0.035, 0.38, 0.035, rot=tuple(rot), maj=64, mnr=8)]
    tangent_u = n.cross(Vector((0, 0, 1))).normalized()
    tangent_v = n.cross(tangent_u).normalized() * -1
    for i in range(16):
        a = i / 16 * math.tau
        d = tangent_u * math.cos(a) + tangent_v * math.sin(a)
        L = 0.3 if i % 2 == 0 else 0.16
        base = p + n * 0.03 + d * 0.4
        gold.append(curved_spike("EmRay", base, d, L, 0.05, flat=0.35, segs=2))
    corona = torus("Egg_Glow_Corona", p + n * 0.045, 0.31, 0.022, rot=tuple(rot), maj=64, mnr=6)
    return disc, gold, corona


def build_cracks(shell, seed=7):
    """Jagged glowing fractures branching out from the emblem; returns tubes + a crack mask fn."""
    rng = random.Random(seed)
    lines = []
    for k in range(7):
        a = -math.pi / 2 + (k - 3) * 0.42 + rng.uniform(-0.1, 0.1)
        t = 0.6 + rng.uniform(-0.05, 0.05)
        pts = []
        da = (k - 3) * 0.05
        dt = rng.choice((-1, 1)) * rng.uniform(0.02, 0.05)
        for step in range(9):
            jitter_a = rng.uniform(-0.12, 0.12)
            jitter_t = rng.uniform(-0.035, 0.035)
            pts.append(egg_point(t, a, 0.004))
            a += da + jitter_a + (0.16 if k > 3 else -0.16 if k < 3 else 0)
            t += dt + jitter_t + (0.04 if k == 3 else 0)
            t = min(0.88, max(0.14, t))
        lines.append(pts)
    tubes = []
    for pts in lines:
        radii = [0.016 * (1 - i / len(pts)) + 0.005 for i in range(len(pts))]
        tubes.append(tube("Crack", pts, radii, subdiv=1))
    cracks = join("Egg_Glow_Cracks", tubes)
    samples = [p for pts in lines for p in pts]
    return cracks, samples


def build_talons():
    """Dragon talons gripping the egg from below, rising from a dark rock base."""
    talons = []
    for k in range(5):
        a = k / 5 * math.tau + math.pi / 2 + math.pi / 5
        out = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-math.sin(a), math.cos(a), 0))
        # a jointed finger: rises from the rock, knuckles outward, curls in to grip the shell
        base = out * 0.95 + Vector((0, 0, 0.3))
        knuckle = out * 1.38 + Vector((0, 0, 0.62))
        mid = egg_point(0.2, a, 0.16)
        grip = egg_point(0.32, a, 0.05)
        tip = egg_point(0.4, a + 0.04, -0.02)
        talons.append(tube("Talon", [base, knuckle, mid, grip, tip], [0.2, 0.17, 0.12, 0.07, 0.006]))
        for s in (1, -1):  # knuckle spurs
            talons.append(curved_spike("Spur", knuckle + side * 0.08 * s, out + Vector((0, 0, 0.6)), 0.2, 0.05))
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=1.3, depth=0.55, location=(0, 0, 0.27))
    rock = bpy.context.active_object
    rock.name = "Egg_Base"
    bm_noise = rock.modifiers.new("Bevel", "BEVEL")
    bm_noise.width, bm_noise.segments = 0.12, 2
    sub = rock.modifiers.new("Sub", "SUBSURF")
    sub.levels = sub.render_levels = 1
    from eclipse_lib import apply_mods
    apply_mods(rock)
    rng = random.Random(3)
    for v in rock.data.vertices:
        v.co += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 0.5))) * 0.05
    smooth_shade(rock, 40)
    return join("Egg_Gold_Talons", talons), rock


def build_egg():
    shell = build_shell()
    bands = build_bands()
    disc, emblem_gold, corona = build_emblem(shell)
    cracks, crack_pts = build_cracks(shell)
    talons, rock = build_talons()
    parts = {
        "Egg_Shell": shell,
        "Egg_Gold_Bands": join("Egg_Gold_Bands", [bands] + emblem_gold),
        "Egg_Emblem": disc,
        "Egg_Glow_Corona": corona,
        "Egg_Glow_Cracks": cracks,
        "Egg_Gold_Talons": talons,
        "Egg_Base": rock,
    }
    budgets = {"Egg_Shell": 6000, "Egg_Gold_Bands": 4000, "Egg_Glow_Cracks": 2000, "Egg_Gold_Talons": 2000}
    for name, ob in parts.items():
        ob.name = ob.data.name = name
        if name in budgets:
            decimate_to(ob, budgets[name])
    return parts, crack_pts
