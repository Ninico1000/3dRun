# FabPro 2000 PXL Slicer

Turn any STL into a printable, encrypted `.pxl` build file for the **FabPro 2000**
DLP resin printer — fully from scratch, no 3D Sprint required. The format was
reverse-engineered and verified by real prints.

> Independent interoperability/research project. **Not affiliated with, or endorsed
> by, 3D Systems.** "3D Sprint" and "FabPro" are trademarks of their owners; used
> here only to describe compatibility. See [`DISCLAIMER.md`](DISCLAIMER.md).

## Features

- **STL → `.pxl`** slicing to 1920×1080, 8-bit paletted layer images (anti-aliased).
- **Browser UI**: load one or more STLs, position/scale on the build plate,
  preview supports, slice, and download — plus a built-in `.pxl` viewer and a
  `.pxl` → STL reconstruction.
- **Automatic supports**: a 3D-Sprint-style support tree (raft lattice + pillars)
  that stops at the part underside; optional honeycomb infill.
- **Headless CLI** for scripting and batch jobs.
- **Correct, verified output**: ZIP(STORE) + ZipCrypto with the printer's built-in
  password, CRLF manifest, correct device/printer type. Prints on real hardware.

## Requirements

- Python 3.8+
- `numpy`, `Pillow`
- Optional: `scikit-image` (only for the `.pxl` → STL reconstruction feature)

## Installation

```bash
git clone https://github.com/Ninico1000/3dRun.git
cd 3dRun
python3 -m venv .venv && source .venv/bin/activate   # recommended
pip install -r requirements.txt
```

On Windows use `py` instead of `python3` and `.venv\Scripts\activate`.

## Usage

### Browser UI

```bash
python3 run.py
```

Opens the interface in your browser (the exact URL is printed in the terminal).
Load an STL (or drag it in), position it, then **Generate & save .pxl**.

### Command line (headless)

```bash
python3 cli.py model.stl out.pxl --scale 1.0 --ss 2
```

Run `python3 cli.py -h` for all options (supports, infill, calibration).

### As a library

```python
from fabproslicer.geometry import load_stl
from fabproslicer.slicer import slice_triangles

tris = load_stl("model.stl")
pxl_bytes, n_layers = slice_triangles(tris, job="model")
open("model.pxl", "wb").write(pxl_bytes)
```

## How it works

A `.pxl` is a ZIP (STORE) archive, ZipCrypto-encrypted with the built-in password
`3DS@Print_pxlSLA!Hybr1d`, containing one 8-bit paletted PNG per layer plus an
INI-style `.inf` manifest **with CRLF line endings** (Unix `\n` is rejected). The
full format specification is in [`docs/FORMAT.md`](docs/FORMAT.md).

## Capabilities & limits

- Build volume 124.8 × 70.2 mm, 50 µm layers, 65 µm pixel pitch.
- **Height is unlimited**: real harvested layer-name streams are used within their
  range and valid unique names are generated beyond; supports are emitted on every
  layer that needs them.
- Exposure/lift parameters come from a real reference manifest; they govern print
  **quality**, not acceptance, and can be tuned in `data/inf_template.inf`.
- A horizontal internal cavity (part–void–part) is not supported at its ceiling
  (pillars stop at the first part layer) — fine for typical parts.

## Project layout

See [`STRUCTURE.md`](STRUCTURE.md) for the module/data tree.

## Documentation

- [`docs/FORMAT.md`](docs/FORMAT.md) — the `.pxl` format specification
- [`CHANGELOG.md`](CHANGELOG.md) — version history
- [`DISCLAIMER.md`](DISCLAIMER.md) — scope, trademarks, safety

## License

[MIT](LICENSE).
