"""Hexagonal honeycomb infill: keep the outer shell + hex walls, hollow the rest."""
import numpy as np
from PIL import Image, ImageFilter

from .config import W, H, PIX_MM

_CACHE = {}


def _honeycomb(cell_mm, wall_px):
    """Hex wall network with wall thickness ~wall_px (cached per (cell, wall))."""
    key = (round(cell_mm, 3), int(wall_px))
    walls = _CACHE.get(key)
    if walls is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        k = 2 * np.pi / max(6.0, cell_mm / PIX_MM)
        f = (np.cos(k * xx)
             + np.cos(k * (0.5 * xx + 0.8660254 * yy))
             + np.cos(k * (-0.5 * xx + 0.8660254 * yy)))
        walls = f < -1.15   # field minima trace thin honeycomb edges
        if wall_px > 1:
            r = max(1, wall_px // 2)
            walls = np.array(Image.fromarray((walls * 255).astype(np.uint8))
                             .filter(ImageFilter.MaxFilter(2 * r + 1))) > 128
        _CACHE[key] = walls
    return walls


def hollow(gray, wall_mm=0.6, cell_mm=2.5):
    """Turn a solid grayscale part layer into shell + honeycomb infill."""
    wall_px = max(1, int(round(wall_mm / PIX_MM)))
    solid = (gray > 32).astype(np.uint8) * 255
    interior = np.array(Image.fromarray(solid).filter(ImageFilter.MinFilter(2 * wall_px + 1))) > 128
    walls = _honeycomb(cell_mm, wall_px)
    out = gray.copy()
    out[interior & ~walls] = 0
    return out
