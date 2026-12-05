# Changelog

All notable milestones of the FabPro 2000 `.pxl` slicer. This history is a
*reconstruction* of the real development: each commit is a genuine, working state
of the tool, in the order the problems were actually solved. (Original timestamps
could not be preserved.)

## v1.0 — refactor into a clean package
- Split the single-file prototype into a readable Python package (`fabproslicer/`)
  with the data (manifest template, name streams) and web UI as plain files under
  `data/` and `web/` — no more embedded base64 blobs.
- Byte-identical output to the proven single-file version (names, layer payloads,
  manifest all verified equal).
- Python < 3.13 compatibility fix (`Path.read_text(newline=...)` → `read_bytes().decode()`).
- Added `cli.py` (headless STL → .pxl) and `run.py` (web app).

## Supports: stop at the part underside
- Support pillars now rise only up to the first occupied layer in each grid cell
  (the part underside) instead of up through the whole part. Verified: 0 support
  pixels overlap the solid part.

## The acceptance gate: CRLF line endings  ← first version that PRINTS
- The manifest (`.inf`) must use Windows `\r\n` line endings. Unix `\n` makes the
  reader abort with **"build file error, aborting"**. This was the single, final
  blocker. With it fixed, a fully from-scratch file passed verify and printed.

## Supports: raft + pillars
- Replaced the uniform dot grid with a 3D-Sprint-like support tree: a connected
  raft lattice on the bottom base layers, then vertical pillars over the footprint.

## Initial from-scratch slicer
- STL → 1920×1080 8-bit paletted PNG layers (anti-aliased), interleaved with
  support images like 3D Sprint.
- 3-stream obfuscated layer names (base / part / support), harvested from real files.
- Byte-identical `.pxl` writer: ZIP (Store) + classic ZipCrypto with the static keys.
- Honeycomb infill, `.pxl` viewer, `.pxl` → STL reconstruction.

---

### Reverse-engineering milestones behind these versions
1. **ZipCrypto** cracked via a known-plaintext attack (PNG signature) → static keys.
2. **PNG layer format** mapped: colortype-3 palette, `gAMA`+`sRGB`, filter None.
3. **Manifest schema** mapped from real reference files (10 sections, 169 lines,
   printer-type field `DeviceID=11006` / `MachineSender`).
4. **Layer-name streams** recovered; later confirmed by independent disassembly of
   `gpmain.dll` that names are **not validated** by the reader (any unique,
   alphabet-legal name works).
5. **Support structure** reproduced from real support trees.
6. **CRLF** identified as the real acceptance gate.
