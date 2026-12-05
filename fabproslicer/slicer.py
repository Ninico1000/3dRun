"""From-scratch slicing: STL triangles -> printable .pxl bytes.

Build structure (image order):  base supports, then per part layer a grayscale
part image + an optional binary support image, interleaved like 3D Sprint.
"""
import numpy as np

from .config import W, H, PIX_MM, LAYER_MM
from .geometry import slice_segments, stitch_loops, rasterize
from .supports import SupportTree
from .infill import hollow
from .names import BASE_NAMES, PART_NAMES, SUPPORT_NAMES
from . import png8, manifest, pxlfile


def slice_triangles(tris, ss=2, sfx=1.0, sfy=1.0, job='custom',
                    base_layers=70, grid_mm=3.0, pillar_mm=0.35,
                    do_infill=False, cell_mm=2.5, wall_mm=0.6, progress=None):
    """Returns (pxl_bytes, n_total_layers)."""
    tris = tris.astype(float).copy()
    tris[:, :, 2] -= tris[:, :, 2].min()           # drop part bottom to z=0
    zmax = tris[:, :, 2].max()
    n_part = int(np.floor(zmax / LAYER_MM))
    if n_part < 1:
        raise ValueError("Modell zu flach")

    # 1) slice every part layer
    part_gray, part_mask = [], []
    for k in range(n_part):
        z = (k + 0.5) * LAYER_MM
        zc = tris[:, :, 2]
        m = (zc.min(1) < z) & (zc.max(1) > z)
        segs = slice_segments(tris[m], z) if m.any() else []
        g = rasterize(stitch_loops(segs), ss, sfx, sfy) if segs else np.zeros((H, W), np.uint8)
        part_gray.append(g)
        part_mask.append(g > 32)
        if progress and (k % 8 == 0 or k == n_part - 1):
            progress(k + 1, n_part)

    # 2) name-stream capacity check
    if base_layers > len(BASE_NAMES):
        raise ValueError(f"base_layers {base_layers} > {len(BASE_NAMES)} verfuegbare Basis-Namen")
    if n_part > len(PART_NAMES):
        raise ValueError(f"Modell zu hoch: {n_part} Part-Layer, aber Namens-Stream deckt nur "
                         f"{len(PART_NAMES)} (~{len(PART_NAMES) * 0.05:.0f} mm) ab. Objekt kleiner skalieren.")

    # 3) assemble images + names in build order
    supports = SupportTree(part_mask, base_layers, grid_mm, pillar_mm)
    images, names, voxels = [], [], 0.0
    for j in range(base_layers):                              # base-support region
        si = supports.image(j)
        images.append(si if si is not None else np.zeros((H, W), np.uint8))
        names.append(BASE_NAMES[j])
    for k in range(n_part):                                   # part layers (+ optional support)
        g = hollow(part_gray[k], wall_mm, cell_mm) if do_infill else part_gray[k]
        voxels += float(g.sum()) / 255.0
        images.append(g)
        names.append(PART_NAMES[k])
        si = supports.image(base_layers + k)
        if si is not None and k < len(SUPPORT_NAMES):
            images.append(si)
            names.append(SUPPORT_NAMES[k])

    # 4) manifest + encode
    n_total = base_layers + n_part
    volume = round(voxels * (PIX_MM ** 2) * LAYER_MM / 16387.064, 7)
    entries = [(names[i], png8.encode(images[i]), 0) for i in range(len(images))]
    entries.append((job + ".inf", manifest.build(n_part, base_layers, n_total, job, volume), 1))
    return pxlfile.write(entries), n_total
