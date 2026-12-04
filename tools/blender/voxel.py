"""Voxelizer: turns source meshes into voxel models (cubes on one shared grid).

Each named part claims voxels in priority order; a voxel is filled when its centre is inside the
source mesh or within `thick` voxels of its surface (so thin things like teeth, wing membranes and
eye shapes survive). Only exposed cube faces are meshed. Painted parts get one colour per voxel,
stored in a small palette texture (every face's UVs sit on one swatch).
"""
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from eclipse_lib import link

# face direction -> the cube corners of that face, counter-clockwise seen from outside
DIRS = [
    ((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
    ((-1, 0, 0), [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)]),
    ((0, 1, 0), [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)]),
    ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
    ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]),
    ((0, 0, -1), [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)]),
]


class Palette:
    COLS, ROWS, SWATCH = 16, 16, 8

    def __init__(self, steps=14):
        self.steps = steps
        self.index = {}
        self.colors = []

    def ids(self, rgb):
        q = np.round(np.clip(rgb, 0, 1) * self.steps).astype(int)
        out = np.empty(len(q), dtype=int)
        for i, key in enumerate(map(tuple, q)):
            if key not in self.index:
                if len(self.colors) >= self.COLS * self.ROWS:  # palette full: reuse the closest swatch
                    arr = np.array(self.colors) * self.steps
                    out[i] = int(np.argmin(((arr - np.array(key)) ** 2).sum(1)))
                    continue
                self.index[key] = len(self.colors)
                self.colors.append(tuple(c / self.steps for c in key))
            out[i] = self.index[key]
        return out

    def uv(self, ids):
        c, r = ids % self.COLS, ids // self.COLS
        return np.stack([(c + 0.5) / self.COLS, (r + 0.5) / self.ROWS], 1)

    def save(self, path):
        w, h = self.COLS * self.SWATCH, self.ROWS * self.SWATCH
        px = np.zeros((h, w, 4), dtype=np.float32)
        px[..., 3] = 1
        for i, col in enumerate(self.colors):
            c, r = i % self.COLS, i // self.COLS
            lin = np.array(col)
            srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1 / 2.4) - 0.055)
            px[r * self.SWATCH:(r + 1) * self.SWATCH, c * self.SWATCH:(c + 1) * self.SWATCH, :3] = srgb
        img = bpy.data.images.new("Palette", w, h, alpha=False)
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        return path


RAY = Vector((0.3127, 0.5231, 0.7928)).normalized()  # skewed so rays don't graze grid-aligned edges


def inside(bvh, p):
    """Winding test along one ray: a point is inside when exits and entries don't balance.
    Works for sharp spikes and overlapping joined pieces, where a nearest-normal test fails."""
    balance, origin = 0, p
    for _ in range(64):
        loc, n, _, _ = bvh.ray_cast(origin, RAY)
        if loc is None:
            break
        balance += 1 if n.dot(RAY) > 0 else -1
        origin = loc + RAY * 1e-4
    return balance != 0


class Grid:
    def __init__(self, lo, hi, vox):
        self.vox = vox
        self.i0 = np.floor(np.array(lo) / vox).astype(int) - 3
        self.shape = tuple(np.ceil(np.array(hi) / vox).astype(int) + 3 - self.i0)
        self.part = np.zeros(self.shape, dtype=np.int16)
        self.color = np.zeros((*self.shape, 3), dtype=np.float32)
        self.names = [None]

    def add(self, name, ob, thick=0.45, painter=None, color=(1, 1, 1)):
        bvh = BVHTree.FromObject(ob, bpy.context.evaluated_depsgraph_get())
        co = np.array([tuple(v.co) for v in ob.data.vertices])
        pad = (thick + 1) * self.vox
        a = np.maximum(np.floor((co.min(0) - pad) / self.vox).astype(int) - self.i0, 0)
        b = np.minimum(np.ceil((co.max(0) + pad) / self.vox).astype(int) - self.i0, np.array(self.shape) - 1)
        pid = len(self.names)
        self.names.append(name)
        idx, pts, nrm = [], [], []
        limit = thick * self.vox
        for i in range(a[0], b[0] + 1):
            for j in range(a[1], b[1] + 1):
                for k in range(a[2], b[2] + 1):
                    if self.part[i, j, k]:
                        continue
                    p = Vector(((i + self.i0[0] + 0.5) * self.vox, (j + self.i0[1] + 0.5) * self.vox,
                                (k + self.i0[2] + 0.5) * self.vox))
                    loc, n, _, d = bvh.find_nearest(p)
                    if loc is None:
                        continue
                    if d < limit or inside(bvh, p):
                        idx.append((i, j, k))
                        pts.append(tuple(p))
                        nrm.append(tuple(n))
        if not idx:
            return 0
        idx = np.array(idx)
        rgb = painter(np.array(pts), np.array(nrm)) if painter else np.broadcast_to(np.array(color), (len(idx), 3))
        self.part[idx[:, 0], idx[:, 1], idx[:, 2]] = pid
        self.color[idx[:, 0], idx[:, 1], idx[:, 2]] = rgb
        return len(idx)

    def mesh(self, name, palette=None):
        """Builds the exposed-face mesh for a part. Faces against another opaque part of the same
        group (name prefix) are hidden; faces against Glow parts are kept, because the game can
        hide those parts."""
        pid = self.names.index(name)
        occ = self.part == pid
        if not occ.any():
            return None
        group = name.split("_")[0]
        hiders = [i for i, n in enumerate(self.names)
                  if n and (i == pid or (n.split("_")[0] == group and "Glow" not in n))]
        hide = np.isin(self.part, hiders)
        verts, cols = [], []
        for (d, corners) in DIRS:
            axis = int(np.argmax(np.abs(d)))
            nb = np.roll(hide, -int(d[axis]), axis=axis)  # grid is padded, so the wrap-around is empty
            ijk = np.argwhere(occ & ~nb)
            if not len(ijk):
                continue
            quad = np.stack([(ijk + np.array(c) + self.i0) * self.vox for c in corners], 1)  # (n, 4, 3)
            verts.append(quad.reshape(-1, 3))
            cols.append(self.color[ijk[:, 0], ijk[:, 1], ijk[:, 2]])
        verts = np.concatenate(verts)
        cols = np.concatenate(cols)
        n = len(verts) // 4
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts.tolist(), [], np.arange(n * 4).reshape(n, 4).tolist())
        if palette is not None:
            uv = np.repeat(palette.uv(palette.ids(cols)), 4, axis=0).astype(np.float32)
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.ravel())
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=self.vox * 0.01)
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new(name, me))
        return ob
