# Project structure

```
fabpro_slicer/
├── run.py                 # start the web app:  python3 run.py
├── cli.py                 # headless:  python3 cli.py model.stl out.pxl
├── requirements.txt
├── README.md / CHANGELOG.md / LICENSE / DISCLAIMER.md
├── data/                  # data (no more base64 blobs)
│   ├── inf_template.inf   # manifest template (CRLF!)
│   ├── names_base.txt     # name stream: base supports
│   ├── names_part.txt     # name stream: part layers
│   └── names_support.txt  # name stream: part supports
├── web/                   # browser UI
│   ├── index.html
│   └── lib/*.js           # three.js + loader/controls
└── fabproslicer/          # Python package (readable code)
    ├── config.py          # constants, paths, keys, alphabet
    ├── crypto.py          # ZipCrypto + CRC-32
    ├── pxlfile.py         # read/write .pxl (ZIP + crypto)
    ├── png8.py            # palette-8 PNG (gAMA/sRGB)
    ├── geometry.py        # STL load, slice, rasterize
    ├── supports.py        # support tree (raft + pillars)
    ├── infill.py          # honeycomb infill
    ├── names.py           # load the 3 name streams
    ├── manifest.py        # build the CRLF manifest
    ├── slicer.py          # orchestration STL -> .pxl
    ├── reconstruct.py     # .pxl -> STL (marching cubes)
    └── server.py          # HTTP server + endpoints
```

Each file is readable on its own; the bulky data (names, template, HTML, JS)
lives as plain files under `data/` and `web/` instead of base64 inside the code.
