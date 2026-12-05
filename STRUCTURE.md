# Projektstruktur

```
fabpro_slicer/
├── run.py                 # Web-App starten:  python3 run.py
├── cli.py                 # Headless:  python3 cli.py model.stl out.pxl
├── requirements.txt
├── README.md / README.en.md
├── data/                  # Daten (keine Base64-Blobs mehr)
│   ├── inf_template.inf   # Manifest-Vorlage (CRLF!)
│   ├── names_base.txt     # Namens-Stream: Basis-Supports
│   ├── names_part.txt     # Namens-Stream: Teil-Layer
│   └── names_support.txt  # Namens-Stream: Teil-Stützen
├── web/                   # Browser-Oberfläche
│   ├── index.html
│   └── lib/*.js           # three.js + Loader/Controls
└── fabproslicer/          # Python-Paket (lesbarer Code)
    ├── config.py          # Konstanten, Pfade, Keys, Alphabet
    ├── crypto.py          # ZipCrypto + CRC-32
    ├── pxlfile.py         # .pxl lesen/schreiben (ZIP + Crypto)
    ├── png8.py            # Palette-8-PNG (gAMA/sRGB)
    ├── geometry.py        # STL laden, slicen, rastern
    ├── supports.py        # Support-Baum (Raft + Säulen)
    ├── infill.py          # Honeycomb-Infill
    ├── names.py           # die 3 Namens-Streams laden
    ├── manifest.py        # CRLF-Manifest bauen
    ├── slicer.py          # Orchestrierung STL -> .pxl
    ├── reconstruct.py     # .pxl -> STL (Marching Cubes)
    └── server.py          # HTTP-Server + Endpoints
```

Jede Datei ist eigenständig lesbar; die großen Daten (Namen, Template, HTML, JS)
liegen als normale Dateien unter `data/` und `web/` statt als Base64 im Code.
