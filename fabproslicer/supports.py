"""Support-tree generation.

Mimics 3D Sprint's structure: a connected raft lattice on the bottom base layers,
then vertical pillars over the part footprint. Each pillar rises only up to the
part underside (the first occupied layer in its grid cell) so pillars never run
up through the solid part.

Takes a precomputed coarse occupancy grid (occ[k, cy, cx]) so the caller never has
to hold full-resolution masks for every layer.
"""
import numpy as np
from PIL import Image, ImageDraw

from .config import W, H, PIX_MM

RAFT_LAYERS = 14   # bottom base layers whose pillars are joined into a raft


class SupportTree:
    def __init__(self, occ, Gh, Gw, base_layers, grid_px, pillar_mm=0.35):
        self.base_layers = base_layers
        self.grid_px = grid_px
        self.r_px = max(2, int(pillar_mm / PIX_MM))
        anyocc = occ.any(0)
        first = np.where(anyocc, occ.argmax(0), -1)             # lowest occupied layer per cell
        self.topbuild = np.where(anyocc, base_layers + first, -1)  # pillar reaches to the underside
        self.cxc = ((np.arange(Gw) + 0.5) * grid_px).astype(int)
        self.cyc = ((np.arange(Gh) + 0.5) * grid_px).astype(int)

    def image(self, build_layer):
        """Binary support image at a given build layer, or None if no support there."""
        dots = self.topbuild > build_layer
        if not dots.any():
            return None
        img = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(img)
        ys, xs = np.where(dots)
        pts = {(int(cy), int(cx)): (int(self.cxc[cx]), int(self.cyc[cy]))
               for cy, cx in zip(ys.tolist(), xs.tolist())}
        if build_layer < RAFT_LAYERS:   # connect adjacent pillars into a raft lattice
            for (cy, cx), (px, py) in pts.items():
                for dcy, dcx in ((0, 1), (1, 0)):
                    nb = (cy + dcy, cx + dcx)
                    if nb in pts:
                        qx, qy = pts[nb]
                        d.line([px, py, qx, qy], fill=255, width=max(2, self.r_px))
        for (px, py) in pts.values():
            d.ellipse([px - self.r_px, py - self.r_px, px + self.r_px, py + self.r_px], fill=255)
        return np.array(img, np.uint8)
