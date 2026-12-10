#!/usr/bin/env python3
"""Headless CLI: slice an STL to a .pxl without the browser.

    python3 cli.py model.stl out.pxl [--scale 1.0] [--ss 2] [--base 70]
                   [--grid 3.0] [--infill] [--cell 2.5] [--wall 0.6]
"""
import argparse
import os

from fabproslicer.geometry import load_stl
from fabproslicer.slicer import slice_triangles


def main():
    ap = argparse.ArgumentParser(description="Slice an STL into a FabPro .pxl")
    ap.add_argument("stl")
    ap.add_argument("out")
    ap.add_argument("--scale", type=float, default=1.0, help="uniform scale applied to the STL")
    ap.add_argument("--ss", type=int, default=2, help="anti-aliasing supersampling (1-4)")
    ap.add_argument("--base", type=int, default=70, help="base-support layers")
    ap.add_argument("--grid", type=float, default=3.0, help="support pillar spacing (mm)")
    ap.add_argument("--pillar", type=float, default=0.35, help="support pillar radius (mm)")
    ap.add_argument("--infill", action="store_true", help="hollow with honeycomb infill")
    ap.add_argument("--no-supports", dest="supports", action="store_false", help="do not generate supports (part on plate)")
    ap.add_argument("--cell", type=float, default=2.5, help="honeycomb cell size (mm)")
    ap.add_argument("--wall", type=float, default=0.6, help="shell / wall thickness (mm)")
    a = ap.parse_args()

    tris = load_stl(a.stl).astype(float) * a.scale
    job = os.path.splitext(os.path.basename(a.out))[0]
    print(f"slicing {len(tris)} triangles ...")
    data, n = slice_triangles(tris, ss=a.ss, job=job, base_layers=a.base, grid_mm=a.grid,
                              pillar_mm=a.pillar, do_infill=a.infill, cell_mm=a.cell, wall_mm=a.wall,
                              do_supports=a.supports,
                              progress=lambda i, t: print(f"\r  layer {i}/{t}", end="", flush=True))
    open(a.out, "wb").write(data)
    print(f"\nwrote {a.out}: {n} layers, {len(data) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
