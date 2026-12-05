# FabPro 2000 `.pxl` Slicer — Reverse Engineering & Toolchain

Reverse engineering of the slicing format of **3D Sprint** (software for the
**FabPro 2000** DLP resin printer) and a standalone slicer that generates
printable `.pxl` files **entirely from scratch** (no reskin).

Goal (CTF): turn an arbitrary STL into a `.pxl` that 3D Sprint's built-in verify
accepts and the printer prints. **Status: solved** — from-scratch files pass
verify and print.

---

## 1. Quick overview

| Topic | Result |
|---|---|
| Container format | ZIP (Store/uncompressed), every entry ZipCrypto-encrypted |
| Encryption | ZipCrypto, **static** internal keys (below) — crack one entry = all |
| Layer images | PNG 1920×1080, 8-bit palette (colortype 3), filter None, **gAMA+sRGB** required |
| Manifest | INI file `*.inf`, 169 lines, **CRLF (`\r\n`) required** |
| Names | 3 separate, deterministic streams (Base / Part / Support) |
| Build structure | `B{nBase}` base supports, then per layer `G`(part) + optional `B`(support) |
| Hardware | pixel 65 µm, layer 50 µm, build area 124.8×70.2 mm, `DeviceID=11006` |

**The blocker chain (in order of discovery):**
ZipCrypto keys → PNG chunks (gAMA/sRGB) → name streams → support structure →
**line endings (`\r\n`)**. The last one was the least obvious and took the longest.

---

## 2. The `.pxl` file format in detail

### 2.1 Container
- Standard ZIP, all entries **Store** (no deflate compression).
- Every entry is **ZipCrypto**-encrypted (classic PKWARE), i.e. a 12-byte
  encryption header precedes the payload.
- Entries: many PNG images with obfuscated 25-char names + **one** `.inf`.

### 2.2 ZipCrypto keys
- The three internal 32-bit keys are **static** across all files (password-derived, identical everywhere):
  ```
  key0 = 0xfcc3aa1e
  key1 = 0x19a04064
  key2 = 0x7bdd612e
  ```
- Recovered via a **known-plaintext attack** (bkcrack) using the known 8-byte PNG signature `89 50 4E 47 0D 0A 1A 0A`.
- Decrypting one entry yields the keys → decrypts every entry of any `.pxl`.
- ZipCrypto check byte on write = `CRC >> 24`.

### 2.3 Layer PNG
- Resolution **1920×1080**, bit depth 8, **colortype 3** (palette), identity grayscale palette.
- Scanline filter is **0 (None)** throughout.
- Chunk order: `IHDR, gAMA, sRGB, PLTE, IDAT, IEND`.
  - `gAMA = 45455` (0x0000B18F), `sRGB` intent = `1`.
- Compression level / IDAT block size is **irrelevant** (real files split IDAT into
  8192-byte blocks; a single IDAT is accepted just the same — verified).
- Two image types:
  - **Part (G)**: grayscale, anti-aliased edges (values 1…254 at the border).
  - **Support/Base (B)**: pure binary ({0,255}).

### 2.4 Manifest `*.inf`
- INI format, **169 lines**, sections in this order:
  `[Style Header] [Build Info] [BUILDINFO] [MATERIALPARAMETERS] [PROJECTOR] [PRINT] [BASELAYER] [LAYER] [REGION] [HOMING MOTOR]`.
- **Line endings MUST be `\r\n` (CRLF).** Unix `\n` → the reader aborts with
  **"build file error, aborting"**. (This was the final, decisive finding.)
- Filename = job name (not a content hash), e.g. `tinystark.inf`.
- Key fields (for this user's printer):
  ```
  DeviceID=11006
  MachineSender=JLJ-RM106-48320
  MaterialCode=2147903749     MaterialName=Proto GRY
  PixelSizeX/Y=0.002559055in  (= 65 µm)
  ScaleFactorX=1.0112  ScaleFactorY=1.0062
  OffsetX=-0.0227  OffsetY=0.0253
  LayerThickness=50 (µm)
  nTotalLayers = nSupportLayers(base) + nPartLayers
  ```
- Convention of real files: `JobName=` (empty), `VBFName=D:\<name>.pxl` (set).
  Field values such as `MaterialVolume` are **not** strictly validated (only format/CRLF matter).

### 2.5 Build structure (image order in the ZIP)
```
[ nBase × base support (B) ]  then per part layer k:  [ part G ]  [ support B  (optional) ]
```
- `nBase` = base support layers (typically 70; raft/lift under the part).
- Supports sit **after** their part layer; if absent, the next part layer follows directly.
- `nSupportLayers` in the manifest counts only the **base** layers, not part-region supports.

### 2.6 Naming (obfuscated 25-char names)
- Alphabet = 86 chars = printable ASCII (0x20–0x7E) **minus** `" * / : < > ? \ |`
  (= exactly the characters legal in Windows filenames).
- **Three separate, deterministic streams**, each indexed by its image type's layer index:
  - `BASE[j]`   → j-th base support image
  - `PART[k]`   → k-th part layer
  - `SUP[k]`    → support for part layer k
- The streams are **globally fixed** (identical across all real files) and
  **disjoint** (a name never appears in two streams).
- Wrong names → the reader cannot find the images → invalid file.
- Mathematical nature: **scrambled mixed-radix counter** (not a hash, not a classic
  PRNG, not an LCG; dominant period 180, sub-period 18/198). Not fully inverted —
  instead "harvested" from real slices (see §5).

---

## 3. The slicer (`fabpro_slicer.py`)

Standalone Python script with an embedded web UI (local HTTP server + Three.js
viewer, everything embedded in the script, no internet required).

**Pipeline:** STL → Z cross-sections @50 µm → anti-aliased 1920×1080 PNG → support
tree (raft + pillars) → 3 name streams → CRLF manifest → ZipCrypto → `.pxl`.

**Features:** multiple STLs, honeycomb infill (cell size / wall thickness), overhang
supports, `.pxl` viewer, `.pxl`→STL reconstruction (marching cubes).

**Dependencies:** Python 3 + `numpy` + `Pillow`; optional `scikit-image`
(only for `.pxl`→STL reconstruction). Run: `python3 fabpro_slicer.py` → browser.

### Support generation (current state)
Rebuilt from the real structure:
- **Raft** (bottom ~14 base layers): adjacent pillars joined by lines → a few large
  connected components (like real), good bed adhesion.
- **Pillars**: ⌀≈0.7 mm, grid ≈3 mm, over the part footprint.
- **Pillars stop at the part underside** (first occupied layer per cell) — they do
  **not** run through the part (verified: 0 overlap).

### Current limits
- Parts up to **~116 mm** tall (2320 part names in the stream).
- Part-region supports (overhangs) only up to **~30 mm** height (597 support names).
- Base stream available up to 2360.
- Known limitation: horizontal **internal cavities** (part–void–part) are not
  supported at the top (the pillar stops at the first part layer). Correct for normal parts.

---

## 4. Verified findings (what was tested and what it proved)

Method throughout: **isolation tests** — change only **one** variable against a
known-good file, then check via 3D Sprint's verify / print.

| Test file | What changed | Result | Proof |
|---|---|---|---|
| early from-scratch (random names) | all self-made, names random | rejected | names must come from the streams |
| `reskin_v1` | real file, part pixels swapped | **prints** | the reskin path works in principle |
| `reencoded_reskin` | real file, **all images** re-encoded with my PNG encoder | **prints** | **my PNG, ZIP, encryption encoders are correct** |
| `reskin_mymanifest` | as above, **only manifest** replaced with mine (`\n`) | rejected | **the cause is in the manifest** |
| manifest compare real↔mine | — | only 3 field diffs visible, but `\n` vs `\r\n` | **CRLF is the cause** |
| `mount` (first from-scratch) | part + my dot supports + `\n` manifest | "build file error" | — |
| `mount_v2` | + raft supports, still `\n` manifest | "build file error" | supports were not the cause |
| `mount_v3` | **CRLF manifest** + raft supports | **prints** | **from-scratch solved** |
| `mount_v4` | pillars stop at underside | (to print) | no more pillars through the part |

**Further verified facts:**
- My encoder's PNG is byte-compatible in every checked field (IHDR, PLTE, gAMA,
  sRGB, filter bytes, pixels identical).
- My `patch_manifest` is, with the CRLF fix, **byte-identical** to the real manifest.
- The name streams reproduce real files exactly: Part 600/600 (Test↔needle),
  442/442 (V1), Support 415/442 (V1), Base 70/70.
- `.inf` name = job name, not a hash.
- The `full` build-plate harvest showed: base supports (B) and part supports (S) are
  **different** streams (not the same, indexed by absolute layer).

---

## 5. Approach / methodology

1. **Cracked ZipCrypto** via bkcrack (known plaintext over the PNG signature) →
   static keys → full access to all entries.
2. **Mapped the format**: PNG chunks, manifest fields, build structure by comparing
   several real files (Test / V1tinystark / target).
3. **Byte-identical round-trip** of the encoder verified (write = original).
4. **Name streams** reconstructed by classifying images (G/B) and index mapping;
   consistency checked across multiple real files; **extended by harvesting**
   (slice tall / support-dense models in 3D Sprint → read out the names).
5. **Mixed-radix analysis** of the names (periods, offsets, GF(2)/LCG tests) —
   nature determined (reversible counter), but not fully inverted.
6. **Native analysis** of `gpmain.dll` (GPCore engine) with radare2 (`pdc`); located
   the reader `getbuildfileinfo.cpp`, the error string "invalid build file",
   CRC/scrambler hints (code heavily obfuscated, no clean decompile).
7. **Isolation tests** (see §4): systematically change one variable, check via verify
   → progressively narrowed to the manifest, then to the line endings.
8. **Supports** parameterized from the real structure (raft pads, pillars ⌀0.66 mm,
   grid 2.4 mm, tips at the underside) and rebuilt.

---

## 6. Tools
- **bkcrack 1.8.1** — ZipCrypto known-plaintext.
- **radare2** (`pdc`) — native analysis of `gpmain.dll` (44 MB GPCore engine).
- **ilspycmd / de4dot** — .NET assemblies (SWIG wrapper `csharp.print.v3.dll`, Geomagic DLLs).
- **Python**: numpy, Pillow, scipy (marching cubes), pure-Python ZipCrypto.
- **Playwright/Chromium** — headless tests of the web UI.

---

## 7. File inventory (see STRUCTURE.md for the full tree)
- `fabpro_slicer.py` — main program (slicer + web UI, everything embedded). **This is the tool.**
- `pxl_decode.py` — ZipCrypto decryption (static keys), entry access.
- `pxl_encode.py` — byte-identical `.pxl` writer (ZipCrypto).
- `pxl_slicer.py` — STL loading & slicing core (CLI).
- `real_slicer.py` — early CLI generator (partly uses random names; superseded by the main tool).
- `master_stream.txt` / `streams3.json` / `B.b64`,`P.b64`,`S.b64` — harvested name streams.

---

## 8. Open / optional items
1. **Pillar density** matched to real (~29 instead of ~73) — purely cosmetic.
2. **Support stream to full height** (currently 30 mm): another harvest with a
   support-dense tall model **or** reverse via Ghidra.
3. **Fully invert the name generator** (mixed-radix scramble) → unlimited height
   without harvests. Alternatively pull the exact algorithm from `gpmain.dll` (Ghidra).
4. **Internal-cavity supports** (overhang detection per height segment instead of global).

---

## 9. Usage
```bash
# dependencies (example Debian/Ubuntu, venv recommended)
python3 -m venv ~/fabpro-env && source ~/fabpro-env/bin/activate && pip install numpy pillow
# optional for .pxl->STL:
pip install scikit-image

# run
python3 run.py          # opens the browser UI (URL shown in the terminal)
```
Load STL(s) → choose parameters → slice → download `.pxl` → verify/print in 3D Sprint.
The built-in viewer also shows existing `.pxl` layer by layer and can reconstruct a
model from the layers.
