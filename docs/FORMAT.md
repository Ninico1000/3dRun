# The `.pxl` build-file format (FabPro 2000 / 3D Sprint)

A reference for the format this tool reads and writes. Status tags: **[proven]**
verified in-tool or by an actual print; **[RE]** recovered from disassembly of
`gpmain.dll` (GPCore, 3D Sprint 3.1.x).

---

## 1. Container  [proven]

- `.pxl` is a **ZIP** archive.
- Every entry is stored with compression method **STORE** (0, no deflate).
- Every entry is encrypted with classic **PKWARE ZipCrypto**.
- **Password:** `3DS@Print_pxlSLA!Hybr1d` — the built-in password 3D Sprint uses
  for every `.pxl`. Running the standard ZipCrypto key init over it reproduces the
  three key registers exactly:

  ```
  key0 = 0xfcc3aa1e   key1 = 0x19a04064   key2 = 0x7bdd612e
  ```

  So **any** standard ZIP library/tool can read and write `.pxl` with this one
  password. (This tool derives the keys from the password in `crypto.py`.)
- 3D Sprint writes entries with the data-descriptor flag (GP bit 3 = `0x08`), so
  the central-directory CRCs may be placeholders — generic unzip tools print a
  benign "bad CRC" warning. This tool writes real CRCs instead; both are accepted.

## 2. Archive contents  [proven]

- **One** manifest, an INI-style `*.inf` (section 4).
- **One PNG per layer** (section 3).
- Layer image filenames: unique labels from an 86-char alphabet (section 5).

## 3. Layer images (PNG)  [proven]

- Resolution **1920 × 1080**.
- **8-bit palette** (indexed, colortype 3), identity grayscale palette, filter None.
- Must include `gAMA` (= 45455) and `sRGB` (intent 1) chunks; chunk order
  `IHDR, gAMA, sRGB, PLTE, IDAT, IEND`. Compression level / IDAT chunking are free.
- White = cure, black = no cure (standard DLP mask).
- Two kinds: **part** layers are grayscale (anti-aliased edges); **support/base**
  layers are pure binary (`{0, 255}`).

## 4. Manifest (`*.inf`)

- Classic INI: `[Section]` headers, `Key=Value` lines.
- **CRLF line endings are mandatory.**  [proven] Unix `\n` makes the reader abort
  with `build file error, aborting`. This is the most common cause of a file that
  looks correct but is rejected.
- Filename = the job name (not a content hash).

The build-file **writer** (`GenerateBuildFile`) holds the manifest as literal
`printf` templates. Units: `in` = inches, `hrs` = hours; `%03d` = 3-digit
zero-padded. 3D Sprint has two families; the **FabPro 2000 (DLP)** uses the
DLP template:  [RE]

```
[Build Info]
Version=%03d   Date=%s   Time=%s
MaterialID=%s  Materialv=%-.3f  PrintMode=%s
TotalHeight=%-.6fin  LayerThickness=%d  RetractionHeight=%d
BaseLayerCount=%d  BaseLayerSpeed=%d  BuildLayerSpeed=%d
BaseLayersCuringTime=%d  BuildLayersCuringTime=%d
<name>LayerTime=%d  LayerLamp=%d
OvertravelThickness=%d  OverTravelTime=%d  OverTravelLamp=%d
ReturnThickness=%d  ReturnTime=%d  ReturnLamp=%d
JobName=%s  JobID=%s  MachineSender=%s
[PlatformMoveUpSpeedTable] %s   [PlatformMoveDownSpeedTable] %s
```

A richer per-section variant (the Style/Build header form) also exists, with
`[Style Header] [Build Info] [BUILDINFO] [MATERIALPARAMETERS] [PROJECTOR] [PRINT]
[BASELAYER] [LAYER] [REGION] [HOMING MOTOR]`. That is the shape of the real
reference manifest shipped in `data/inf_template.inf` (169 lines).

Key fields for this printer (from a real FabPro 2000 file):

```
DeviceID=11006
MachineSender=JLJ-RM106-48320
MaterialCode=2147903749   MaterialName=Proto GRY
PixelSizeX = PixelSizeY = 0.002559055in   (= 65 µm)
ScaleFactorX=1.0112   ScaleFactorY=1.0062
OffsetX=-0.0227   OffsetY=0.0253
LayerThickness=50 (µm)
nTotalLayers = nSupportLayers(base) + nPartLayers
```

Convention of real files: `JobName=` empty, `VBFName=D:\<name>.pxl`. Numeric field
values (volume, times, …) are not strictly validated — only the format and the
printer/device-type field are.

Physical meaning (quality, not acceptance): `LayerThickness` / `BaseLayerThickness`
(µm), `BaseLayerCount` (burn-in layers), `*CuringTime` / `LayerTime` (UV exposure
ms), `*LayerSpeed` / `OverTravel*` / `Return*` / `RetractionHeight` (platform
peel/lift), `LayerLamp` / `LED*` / `Dp` / `Ec` (lamp power + resin cure law).

## 5. Layer-image filenames  [RE, with a proven conclusion]

- Alphabet = 86 chars = printable ASCII `0x20..0x7E` minus the 9 Windows-illegal
  filename chars `" * / : < > ? \ |`.
- The generator uses genuine randomness (a random first char, a random unique
  trailing char, and global "already used" state), so the sequence is **not
  reproducible**. **Therefore the reader does not validate names** — any unique,
  alphabet-legal label prints. This tool uses real harvested name streams for
  fidelity within their range and generates unique names beyond (unlimited height).

## 6. Acceptance gate  [RE]

The reader (`GetBuildFileInfo`) is data-driven (a generic INI parser over a
key/section descriptor table). The real gates are: **valid ZIP + ZipCrypto**,
**CRLF manifest**, **8-bit paletted 1920×1080 PNGs**, and a **declared
printer/device type** matching the FabPro 2000. Supports are optional — a build
with `nSupportLayers=0` and no support images is valid.

## 7. Minimal recipe to build a printable `.pxl`  [proven]

1. Render each layer to a 1920×1080 8-bit paletted PNG (white = cure).
2. Give each layer PNG a unique alphabet-legal filename.
3. Write the `.inf` manifest, INI style, **with CRLF line endings**, mirroring a
   known-good manifest (including the FabPro 2000 device/printer-type field).
4. Pack all entries into a ZIP, method **STORE**, ZipCrypto with password
   `3DS@Print_pxlSLA!Hybr1d`.

Verified to print on the FabPro 2000.
