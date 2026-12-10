"""From-scratch slicing: STL triangles -> printable .pxl bytes.

Build structure (image order):  base supports, then per part layer a grayscale
part image + an optional binary support image, interleaved like 3D Sprint.

Memory-lean: each layer is PNG-encoded as soon as it is produced, and support
placement uses a small coarse occupancy grid, so even tall / high-triangle models
do not accumulate thousands of full-resolution arrays in RAM.
"""
import numpy as np

from .config import W, H, PIX_MM, LAYER_MM
from .geometry import slice_segments, stitch_loops, rasterize
from .supports import SupportTree
from .infill import hollow
from .names import BASE_NAMES, PART_NAMES, SUPPORT_NAMES, make_unique_names
from . import png8, manifest, pxlfile


def slice_triangles(tris, ss=2, sfx=1.0, sfy=1.0, job='custom',
                    base_layers=70, grid_mm=3.0, pillar_mm=0.35,
                    do_infill=False, cell_mm=2.5, wall_mm=0.6, do_supports=True, progress=None):
    """Returns (pxl_bytes, n_total_layers)."""
    tris = tris.astype(float).copy()
    tris[:, :, 2] -= tris[:, :, 2].min()           # drop part bottom to z=0
    zmax = tris[:, :, 2].max()
    n_part = int(np.floor(zmax / LAYER_MM))
    if n_part < 1:
        raise ValueError("Model too flat")
    if not do_supports:
        base_layers = 0                              # no supports: part prints directly on the plate

    grid_px = max(2, int(grid_mm / PIX_MM))
    Gh, Gw = H // grid_px, W // grid_px

    # 1) slice each part layer, encode its PNG immediately, and accumulate a coarse
    #    occupancy grid for support placement (never hold full-res masks for all layers)
    part_png = []
    occ = np.zeros((n_part, Gh, Gw), bool)
    voxels = 0.0
    zc = tris[:, :, 2]
    for k in range(n_part):
        z = (k + 0.5) * LAYER_MM
        m = (zc.min(1) < z) & (zc.max(1) > z)
        segs = slice_segments(tris[m], z) if m.any() else []
        g = rasterize(stitch_loops(segs), ss, sfx, sfy) if segs else np.zeros((H, W), np.uint8)
        mask = g > 32                                # solid footprint (before infill) for supports
        occ[k] = mask[:Gh * grid_px, :Gw * grid_px].reshape(Gh, grid_px, Gw, grid_px).any(axis=(1, 3))
        if do_infill:
            g = hollow(g, wall_mm, cell_mm)
        voxels += float(g.sum()) / 255.0
        part_png.append(png8.encode(g))
        if progress and (k % 8 == 0 or k == n_part - 1):
            progress(k + 1, n_part)

    # 2) names: harvested streams within range, generated unique names beyond.
    #    (The reader does NOT validate names, so unlimited height is fine.)
    used = set(BASE_NAMES) | set(PART_NAMES) | set(SUPPORT_NAMES)

    def pick(stream, idx):
        return stream[idx] if idx < len(stream) else make_unique_names(1, used)[0]

    # 3) supports (optional) + assemble entries, encoding each support image on the fly
    supports = SupportTree(occ, Gh, Gw, base_layers, grid_px, pillar_mm) if do_supports else None
    blank = np.zeros((H, W), np.uint8)
    entries = []
    for j in range(base_layers):                              # base-support region (empty if supports off)
        si = supports.image(j)
        entries.append((pick(BASE_NAMES, j), png8.encode(si if si is not None else blank), 0))
    for k in range(n_part):                                   # part layers (+ optional overhang support)
        entries.append((pick(PART_NAMES, k), part_png[k], 0))
        if do_supports:
            si = supports.image(base_layers + k)
            if si is not None:
                entries.append((pick(SUPPORT_NAMES, k), png8.encode(si), 0))

    n_total = base_layers + n_part
    volume = round(voxels * (PIX_MM ** 2) * LAYER_MM / 16387.064, 7)
    entries.append((job + ".inf", manifest.build(n_part, base_layers, n_total, job, volume), 1))
    return pxlfile.write(entries), n_total
