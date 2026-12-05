"""STL slicing: triangle cross-sections, loop stitching, even-odd rasterization."""
import struct
from collections import defaultdict

import numpy as np
from PIL import Image, ImageDraw

from .config import W, H, PIX_MM


def load_stl(path):
    """Load a binary or ASCII STL into an (N, 3, 3) float array."""
    data = open(path, 'rb').read()
    if data[:5].lower() == b'solid' and b'facet' in data[:2048]:
        verts = []
        for line in data.decode('latin1', 'ignore').splitlines():
            p = line.split()
            if len(p) == 4 and p[0] == 'vertex':
                verts.append([float(p[1]), float(p[2]), float(p[3])])
        return np.array(verts, np.float32).reshape(-1, 3, 3)
    n = struct.unpack('<I', data[80:84])[0]
    tris = np.zeros((n, 3, 3), np.float32)
    for i in range(n):
        off = 84 + i * 50 + 12
        tris[i] = np.array(struct.unpack('<9f', data[off:off + 36]), np.float32).reshape(3, 3)
    return tris


def slice_segments(tris, z):
    """Intersect triangles with plane Z=z -> list of 2D segments."""
    segs = []
    for t in tris:
        zc = t[:, 2]
        below = (zc < z).sum()
        if below == 0 or below == 3:
            continue
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            za, zb = t[a, 2], t[b, 2]
            if (za < z) != (zb < z):
                u = (z - za) / (zb - za)
                pts.append((t[a, 0] + u * (t[b, 0] - t[a, 0]),
                            t[a, 1] + u * (t[b, 1] - t[a, 1])))
        if len(pts) == 2:
            segs.append((pts[0], pts[1]))
    return segs


def stitch_loops(segs, q=1e-3):
    """Chain segments into closed loops by matching quantized endpoints."""
    key = lambda p: (round(p[0] / q), round(p[1] / q))
    adj = defaultdict(list)
    for s in segs:
        a, b = key(s[0]), key(s[1])
        adj[a].append((b, s[1]))
        adj[b].append((a, s[0]))
    used = set()
    eid = lambda a, b: (a, b) if a < b else (b, a)
    loops = []
    for s in segs:
        a0, b0 = key(s[0]), key(s[1])
        if eid(a0, b0) in used:
            continue
        used.add(eid(a0, b0))
        loop = [s[0], s[1]]
        cur = b0
        for _ in range(len(segs) + 2):
            moved = False
            for nb, npt in adj.get(cur, []):
                if eid(cur, nb) in used:
                    continue
                used.add(eid(cur, nb))
                loop.append(npt)
                cur = nb
                moved = True
                break
            if not moved or cur == a0:
                break
        if len(loop) >= 3:
            loops.append(loop)
    return loops


def rasterize(loops, ss, sfx, sfy):
    """Even-odd fill loops (mm) to a 1920x1080 uint8 image. X is mirrored to match
    3D Sprint. ss = supersampling factor for anti-aliasing."""
    acc = None
    for loop in loops:
        poly = [((W / 2 - x / PIX_MM * sfx) * ss, (H / 2 - y / PIX_MM * sfy) * ss)
                for (x, y) in loop]
        im = Image.new('L', (W * ss, H * ss), 0)
        ImageDraw.Draw(im).polygon(poly, fill=255)
        a = np.array(im, np.uint8)
        acc = a if acc is None else (acc ^ a)   # XOR = even-odd (handles holes)
    if acc is None:
        acc = np.zeros((H * ss, W * ss), np.uint8)
    if ss > 1:
        return np.array(Image.fromarray(acc, 'L').resize((W, H), Image.BOX), np.uint8)
    return acc


def coarse_occ(part_mask, grid_px):
    """Downsample part masks to a grid: occ[k, cy, cx] = any part pixel in that cell."""
    nP = len(part_mask)
    Gh, Gw = H // grid_px, W // grid_px
    occ = np.zeros((nP, Gh, Gw), bool)
    for k, m in enumerate(part_mask):
        occ[k] = m[:Gh * grid_px, :Gw * grid_px].reshape(Gh, grid_px, Gw, grid_px).any(axis=(1, 3))
    return occ, Gh, Gw
