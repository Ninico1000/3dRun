# FabPro 2000 `.pxl` Slicer — Reverse Engineering & Toolchain

Reverse-Engineering des Slicing-Formats von **3D Sprint** (Software für den
**FabPro 2000** DLP-Harz-Drucker) und ein eigenständiger Slicer, der druckbare
`.pxl`-Dateien **komplett selbst erzeugt** (kein Reskin).

Ziel (CTF): aus einer beliebigen STL eine `.pxl` bauen, die der in 3D Sprint
eingebaute Verify akzeptiert und die der Drucker druckt. **Status: gelöst** —
From-Scratch-Dateien gehen durch Verify und drucken.

---

## 1. Schnellüberblick

| Thema | Ergebnis |
|---|---|
| Container-Format | ZIP (Store/unkomprimiert), jede Entry ZipCrypto-verschlüsselt |
| Verschlüsselung | ZipCrypto, **statische** interne Keys (s.u.) — ein Entry knacken = alle |
| Layer-Bilder | PNG 1920×1080, 8-bit Palette (colortype 3), Filter None, **gAMA+sRGB** Pflicht |
| Manifest | INI-Datei `*.inf`, 169 Zeilen, **CRLF (`\r\n`) Pflicht** |
| Namen | 3 getrennte, deterministische Streams (Base / Part / Support) |
| Aufbau | `B{nBase}` Basis-Supports, dann je Layer `G`(Teil) + optional `B`(Stütze) |
| Hardware | Pixel 65 µm, Layer 50 µm, Bauraum 124.8×70.2 mm, Gerät `DeviceID=11006` |

**Die Blocker-Kette (in Reihenfolge der Entdeckung):**
ZipCrypto-Keys → PNG-Chunks (gAMA/sRGB) → Namens-Streams → Support-Struktur →
**Zeilenenden (`\r\n`)**. Der letzte war der unscheinbarste und hat am längsten
gekostet.

---

## 2. Dateiformat `.pxl` im Detail

### 2.1 Container
- Standard-ZIP, alle Einträge **Store** (keine Deflate-Kompression).
- Jeder Eintrag ist **ZipCrypto**-verschlüsselt (klassisches PKWARE),
  d.h. 12 Byte Verschlüsselungs-Header vor den Nutzdaten.
- Einträge: viele PNG-Bilder mit obfuskierten 25-Zeichen-Namen + **eine** `.inf`.

### 2.2 ZipCrypto-Keys
- Die drei internen 32-bit-Keys sind über alle Dateien **statisch** (passwort-abgeleitet, überall gleich):
  ```
  key0 = 0xfcc3aa1e
  key1 = 0x19a04064
  key2 = 0x7bdd612e
  ```
- Gefunden per **Known-Plaintext-Angriff** (bkcrack) über die bekannte 8-Byte-PNG-Signatur `89 50 4E 47 0D 0A 1A 0A`.
- Ein Eintrag entschlüsseln liefert die Keys → damit alle Einträge jeder `.pxl`.
- ZipCrypto-Prüfbyte beim Schreiben = `CRC >> 24`.

### 2.3 Layer-PNG
- Auflösung **1920×1080**, Bittiefe 8, **Colortype 3** (Palette), Identity-Graustufen-Palette.
- Scanline-Filter durchgehend **0 (None)**.
- Chunk-Reihenfolge: `IHDR, gAMA, sRGB, PLTE, IDAT, IEND`.
  - `gAMA = 45455` (0x0000B18F), `sRGB`-Intent = `1`.
- Kompressionsgrad / IDAT-Blockgröße ist **egal** (echte Dateien splitten IDAT
  in 8192-Byte-Blöcke; ein einzelnes IDAT wird genauso akzeptiert — verifiziert).
- Zwei Bildtypen:
  - **Teil (G)**: Graustufen, antialiased Kanten (Werte 1…254 am Rand).
  - **Stütze/Basis (B)**: rein binär ({0,255}).

### 2.4 Manifest `*.inf`
- INI-Format, **169 Zeilen**, Sektionen in dieser Reihenfolge:
  `[Style Header] [Build Info] [BUILDINFO] [MATERIALPARAMETERS] [PROJECTOR] [PRINT] [BASELAYER] [LAYER] [REGION] [HOMING MOTOR]`.
- **Zeilenenden MÜSSEN `\r\n` (CRLF) sein.** Unix-`\n` → der Reader bricht mit
  **„build file error, aborting"** ab. (Das war der letzte und entscheidende Fund.)
- Dateiname = Job-Name (kein Content-Hash), z.B. `tinystark.inf`.
- Wichtige Felder (für den Drucker des Nutzers):
  ```
  DeviceID=11006
  MachineSender=JLJ-RM106-48320
  MaterialCode=2147903749     MaterialName=Proto GRY
  PixelSizeX/Y=0.002559055in  (= 65 µm)
  ScaleFactorX=1.0112  ScaleFactorY=1.0062
  OffsetX=-0.0227  OffsetY=0.0253
  LayerThickness=50 (µm)
  nTotalLayers = nSupportLayers(Basis) + nPartLayers
  ```
- Konvention echter Dateien: `JobName=` (leer), `VBFName=D:\<name>.pxl` (gesetzt).
  Feldwerte wie `MaterialVolume` werden **nicht** streng geprüft (nur das Format/CRLF zählt).

### 2.5 Bauaufbau (Reihenfolge der Bilder in der ZIP)
```
[ nBase × Basis-Support (B) ]  dann je Part-Layer k:  [ Teil G ]  [ Stütze B  (optional) ]
```
- `nBase` = Basis-Support-Schichten (typisch 70; Raft/Lift unter dem Teil).
- Supports stehen **nach** ihrem Teil-Layer; fehlt die Stütze, folgt direkt der nächste Teil-Layer.
- `nSupportLayers` im Manifest zählt nur die **Basis**-Schichten, nicht die Teil-Stützen.

### 2.6 Namensgebung (obfuskierte 25-Zeichen-Namen)
- Alphabet = 86 Zeichen = druckbares ASCII (0x20–0x7E) **minus** `" * / : < > ? \ |`
  (= genau die unter Windows dateinamen-erlaubten Zeichen).
- **Drei getrennte, deterministische Streams**, jeweils nach dem Index ihres Bildtyps:
  - `BASE[j]`   → j-tes Basis-Support-Bild
  - `PART[k]`   → k-ter Teil-Layer
  - `SUP[k]`    → Stütze zu Teil-Layer k
- Die Streams sind **global fix** (über alle echten Dateien identisch) und
  **disjunkt** (ein Name taucht nie in zwei Streams auf).
- Falsche Namen → der Reader erkennt die Bilder nicht → ungültige Datei.
- Mathematische Natur: **gescrambelter Mixed-Radix-Zähler** (kein Hash, kein
  klassisches PRNG, kein LCG; dominante Periode 180, Nebenperiode 18/198).
  Nicht vollständig invertiert — stattdessen aus echten Slices „geerntet" (s. §5).

---

## 3. Der Slicer (`fabpro_slicer.py`)

Eigenständiges Python-Skript mit eingebettetem Web-UI (lokaler HTTP-Server +
Three.js-Viewer, alles im Skript eingebettet, keine Internetverbindung nötig).

**Pipeline:** STL → Z-Schnitte @50 µm → antialiased 1920×1080-PNG → Support-Baum
(Raft + Säulen) → 3 Namens-Streams → CRLF-Manifest → ZipCrypto → `.pxl`.

**Features:** mehrere STLs, Honeycomb-Infill (Zellgröße/Wandstärke), Overhang-
Supports, `.pxl`-Viewer, `.pxl`→STL-Rekonstruktion (Marching Cubes).

**Abhängigkeiten:** Python 3 + `numpy` + `Pillow`; optional `scikit-image`
(nur für `.pxl`→STL-Rekonstruktion). Start: `python3 fabpro_slicer.py` → Browser.

### Support-Erzeugung (aktueller Stand)
Nachgebaut aus der echten Struktur:
- **Raft** (unterste ~14 Basis-Layer): benachbarte Säulen mit Linien verbunden →
  wenige große Komponenten (wie echt), gute Bett-Haftung.
- **Säulen**: ⌀≈0.7 mm, Raster ≈3 mm, über der Teil-Grundfläche.
- **Säulen stoppen an der Teil-Unterseite** (erste belegte Schicht je Zelle) —
  sie laufen **nicht** durch das Bauteil (verifiziert: 0 Überlappung).

### Aktuelle Grenzen
- Teile bis **~116 mm** Höhe (2320 Part-Namen im Stream).
- Teil-Stützen (Überhänge) nur bis **~30 mm** Höhe (597 Support-Namen).
- Basis-Stream bis 2360 vorhanden.
- Bekannte Einschränkung: horizontale **Innenhöhlen** (Teil–Hohlraum–Teil) werden
  oben nicht gestützt (Säule stoppt an der ersten Teilschicht). Für normale Teile korrekt.

---

## 4. Verifizierte Erkenntnisse (was getestet wurde und was es bewies)

Methode durchgehend: **Isolationstests** — immer nur **eine** Variable gegen eine
bekannt-gute Datei ändern, dann durch den 3D-Sprint-Verify / Druck prüfen.

| Testdatei | Was geändert | Ergebnis | Beweis |
|---|---|---|---|
| frühe From-Scratch (Zufallsnamen) | alles selbst, Namen zufällig | abgelehnt | Namen müssen aus den Streams stammen |
| `reskin_v1` | echtes Teil, Teil-Pixel getauscht | **druckt** | Reskin-Weg funktioniert grundsätzlich |
| `reencoded_reskin` | echte Datei, **alle Bilder** mit meinem PNG-Encoder neu | **druckt** | **mein PNG-, ZIP-, Verschlüsselungs-Encoder ist korrekt** |
| `reskin_mymanifest` | wie oben, **nur Manifest** durch meins (`\n`) | abgelehnt | **Ursache liegt im Manifest** |
| Manifest-Vergleich echt↔meins | — | nur 3 Feld-Diffs sichtbar, aber `\n` vs `\r\n` | **CRLF ist die Ursache** |
| `mount` (erste From-Scratch) | Teil + meine Dot-Supports + `\n`-Manifest | „build file error" | — |
| `mount_v2` | + Raft-Supports, noch `\n`-Manifest | „build file error" | Supports waren nicht die Ursache |
| `mount_v3` | **CRLF-Manifest** + Raft-Supports | **druckt** | **From-Scratch gelöst** |
| `mount_v4` | Säulen stoppen an Unterseite | (zum Druck) | keine Säulen mehr durch das Teil |

**Weitere verifizierte Fakten:**
- PNG meines Encoders ist in allen geprüften Feldern byte-kompatibel (IHDR, PLTE,
  gAMA, sRGB, Filterbytes, Pixel identisch).
- Manifest meines `patch_manifest` ist mit CRLF-Fix **byte-identisch** zum echten.
- Namens-Streams reproduzieren echte Dateien exakt: Part 600/600 (Test↔Nadel),
  442/442 (V1), Support 415/442 (V1), Base 70/70.
- `.inf`-Name = Job-Name, kein Hash.
- Der `full`-Bauraum-Harvest zeigte: Basis-Supports (B) und Teil-Supports (S) sind
  **verschiedene** Streams (nicht derselbe, nach absoluter Schicht indiziert).

---

## 5. Vorgehen / Methodik

1. **ZipCrypto geknackt** per bkcrack (Known-Plaintext über PNG-Signatur) →
   statische Keys → voller Zugriff auf alle Einträge.
2. **Format kartiert**: PNG-Chunks, Manifest-Felder, Bauaufbau durch Vergleich
   mehrerer echter Dateien (Test / V1tinystark / target).
3. **Byte-identischer Round-Trip** des Encoders verifiziert (Schreiben = Original).
4. **Namens-Streams** rekonstruiert durch Klassifikation (G/B) und Index-Zuordnung;
   Konsistenz über mehrere echte Dateien geprüft; **per Harvest verlängert**
   (hohe/support-dichte Modelle in 3D Sprint slicen → Namen auslesen).
5. **Mixed-Radix-Analyse** der Namen (Perioden, Offsets, GF(2)-/LCG-Tests) — Natur
   bestimmt (umkehrbarer Zähler), aber nicht vollständig invertiert.
6. **Native-Analyse** von `gpmain.dll` (GPCore-Engine) mit radare2 (`pdc`); Reader
   `getbuildfileinfo.cpp`, Fehlerstring „invalid build file", CRC-/Scrambler-Hinweise
   lokalisiert (Code stark obfuskiert, kein sauberer Decompile).
7. **Isolationstests** (s. §4): systematisch eine Variable ändern, durch den Verify
   prüfen → schrittweise auf das Manifest, dann auf die Zeilenenden eingegrenzt.
8. **Supports** aus der echten Struktur parametrisiert (Raft-Pads, Säulen ⌀0.66 mm,
   Raster 2.4 mm, Spitzen an der Unterseite) und nachgebaut.

---

## 6. Werkzeuge
- **bkcrack 1.8.1** — ZipCrypto Known-Plaintext.
- **radare2** (`pdc`) — native Analyse von `gpmain.dll` (44 MB GPCore-Engine).
- **ilspycmd / de4dot** — .NET-Assemblies (SWIG-Wrapper `csharp.print.v3.dll`, Geomagic-DLLs).
- **Python**: numpy, Pillow, scipy (Marching Cubes), reine Python-ZipCrypto.
- **Playwright/Chromium** — Headless-Tests des Web-UI.

---

## 7. Datei-Inventar (Toolchain)
- `fabpro_slicer.py` — Hauptprogramm (Slicer + Web-UI, alles eingebettet). **Das ist das Tool.**
- `pxl_decode.py` — ZipCrypto-Entschlüsselung (statische Keys), Entry-Zugriff.
- `pxl_encode.py` — byte-identischer `.pxl`-Writer (ZipCrypto).
- `pxl_slicer.py` — STL-Laden & Slicing-Kern (CLI).
- `real_slicer.py` — früher CLI-Generator (nutzt teils Zufallsnamen; vom Haupt-Tool abgelöst).
- `master_stream.txt` / `streams3.json` / `B.b64`,`P.b64`,`S.b64` — geerntete Namens-Streams.

---

## 8. Offene / optionale Punkte
1. **Säulendichte** an echt angleichen (~29 statt ~73) — rein kosmetisch.
2. **Support-Stream bis volle Höhe** (aktuell 30 mm): weiterer Harvest mit einem
   support-dichten hohen Modell **oder** Reverse via Ghidra.
3. **Namens-Generator vollständig invertieren** (Mixed-Radix-Scramble) → unbegrenzte
   Höhe ohne Harvests. Alternativ den exakten Algorithmus aus `gpmain.dll` (Ghidra) holen.
4. **Innenhöhlen-Supports** (Überhang-Erkennung pro Höhenabschnitt statt global).

---

## 9. Benutzung
```bash
# Abhängigkeiten (Beispiel Debian/Ubuntu, venv empfohlen)
python3 -m venv ~/fabpro-env && source ~/fabpro-env/bin/activate && pip install numpy pillow
# optional für .pxl->STL:
pip install scikit-image

# starten
python3 fabpro_slicer.py          # öffnet http://127.0.0.1:8000 im Browser
```
STL(s) laden → Parameter wählen → slicen → `.pxl` herunterladen → in 3D Sprint
verifizieren/drucken. Der eingebaute Viewer zeigt auch bestehende `.pxl` Schicht
für Schicht und kann ein Modell aus den Schichten rekonstruieren.
