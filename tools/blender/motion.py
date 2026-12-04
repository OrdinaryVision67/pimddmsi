"""Applies PetMotion.json clips to the Blender armature with the same maths as src/shared/Rig.luau."""
import json, math, os
from mathutils import Matrix, Vector

# Creature axes (X right, Y up, Z back) as columns in Blender coordinates (Blender: forward -Y, up +Z).
C = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))


def load(root):
    return json.load(open(os.path.join(root, "src", "shared", "PetMotion.json")))


def angles(spec, t):
    bias = spec.get("Bias", [0, 0, 0])
    out = []
    for i, axis in enumerate("XYZ"):
        v = bias[i] + sum(a * math.sin(f * t + p) for a, f, p in spec.get(axis, []))
        if axis == "Z":
            v += spec.get("Spin", 0) * t
        out.append(v)
    return out


def sample(motion, clip, t):
    c = motion[clip]
    bones = {name: angles(spec, t) for name, spec in c["Bones"].items()}
    return bones, angles(c.get("Body", {}), t)


def blend(a, b, k):
    (ba, oa), (bb, ob) = a, b
    names = set(ba) | set(bb)
    zero = [0, 0, 0]
    bones = {n: [ba.get(n, zero)[i] + (bb.get(n, ba.get(n, zero) if n == "Halo" else zero)[i] - ba.get(n, zero)[i]) * k
                 for i in range(3)] for n in names}
    return bones, [oa[i] + (ob[i] - oa[i]) * k for i in range(3)]


def apply(arm, pose, height):
    bones, body = pose
    for pb in arm.pose.bones:
        x, y, z = bones.get(pb.name, (0, 0, 0))
        r = Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(z, 3, "Z")  # CFrame.Angles
        rest = pb.bone.matrix_local.to_3x3()
        pb.matrix_basis = (rest.transposed() @ (C @ r @ C.transposed()) @ rest).to_4x4()
    arm.location = C @ Vector(body) * height
