"""Reconstruct a 3D STL from a decoded .pxl's part layers (marching cubes)."""
import io
import struct

import numpy as np
from PIL import Image

from .config import W, H, PIX_MM, LAYER_MM


def classify_kinds(layers):
    """Return a string of 'G' (grayscale part) / 'B' (binary support) per layer."""
    out = []
    for payload in layers:
        a = np.array(Image.open(io.BytesIO(payload)).convert('L'))
        out.append('G' if len(np.unique(a)) > 2 else 'B')
    return ''.join(out)


def reconstruct_stl(layers, kinds, D=4):
    """Stack part layers into a voxel volume and marching-cube a binary STL.

    D = XY downsample factor (keeps the mesh light). Requires scikit-image.
    """
    from skimage import measure
    part = [l for l, k in zip(layers, kinds) if k == 'G'] or layers
    Hs, Ws = H // D, W // D
    vol = np.zeros((len(part) + 2, Hs, Ws), np.float32)
    for i, payload in enumerate(part):
        a = (np.array(Image.open(io.BytesIO(payload)).convert('L'))[:Hs * D, :Ws * D]
             .reshape(Hs, D, Ws, D).max(axis=(1, 3)))
        vol[i + 1] = (a > 64)
    verts, faces, _, _ = measure.marching_cubes(vol, 0.5, spacing=(LAYER_MM, PIX_MM * D, PIX_MM * D))
    V = np.column_stack([verts[:, 2], verts[:, 1], verts[:, 0]]).astype(np.float32)
    tri = V[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-9)
    data = np.zeros((len(faces), 12), np.float32)
    data[:, 0:3] = n
    data[:, 3:6] = tri[:, 0]
    data[:, 6:9] = tri[:, 1]
    data[:, 9:12] = tri[:, 2]
    rec = np.zeros((len(faces), 50), np.uint8)
    rec[:, :48] = data.view(np.uint8).reshape(len(faces), 48)
    return b'\0' * 80 + struct.pack('<I', len(faces)) + rec.tobytes()
