"""Support-tree generation.

A pillar is placed in every empty cell that has part material above it in the same
column (grid cell). This supports BOTH outer overhangs (the part's underside) and
INNER overhangs (the ceiling of a cavity inside the part: part -> void -> part).
Pillars never run through solid part. The bottom base layers are joined into a
connected raft lattice.

Takes a precomputed coarse occupancy grid occ[k, cy, cx] so the caller never holds
full-resolution masks for every layer.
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
        self.anyocc = occ.any(0)
        n = occ.shape[0]
        idx = np.arange(n)[:, None, None]
        top = np.where(self.anyocc, (occ * idx).max(0), -1)     # highest occupied layer per column
        # support an empty cell if some part layer is above it in this column
        # -> covers outer overhangs (below the part) AND inner overhangs (cavity ceilings)
        self.sup_part = (~occ) & (idx < top) & self.anyocc      # (n, Gh, Gw) bool
        self.cxc = ((np.arange(Gw) + 0.5) * grid_px).astype(int)
        self.cyc = ((np.arange(Gh) + 0.5) * grid_px).astype(int)

    def _dots(self, build_layer):
        if build_layer < self.base_layers:
            return self.anyocc                                   # base region: raft under the whole footprint
        k = build_layer - self.base_layers
        if k >= self.sup_part.shape[0]:
            return None
        return self.sup_part[k]

    def image(self, build_layer):
        """Binary support image at a build layer, or None if no support there."""
        dots = self._dots(build_layer)
        if dots is None or not dots.any():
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
