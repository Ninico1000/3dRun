"""Palette-8 PNG encoder matching 3D Sprint's layer images.

Colortype 3 (palette) with an identity grayscale palette, filter None, and the
gAMA + sRGB chunks the reader expects. Compression level / IDAT chunking do not
matter to the reader.
"""
import struct
import zlib

_PALETTE = bytes([v for i in range(256) for v in (i, i, i)])   # identity gray palette


def _chunk(tag, data):
    body = tag + data
    return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)


def encode(arr):
    """arr: (H, W) uint8 palette indices -> PNG byte string."""
    h, w = arr.shape
    ihdr = struct.pack('>IIBBBBB', w, h, 8, 3, 0, 0, 0)
    raw = bytearray()
    for y in range(h):
        raw.append(0)                 # per-scanline filter: None
        raw += arr[y].tobytes()
    return (b'\x89PNG\r\n\x1a\n'
            + _chunk(b'IHDR', ihdr)
            + _chunk(b'gAMA', struct.pack('>I', 45455))
            + _chunk(b'sRGB', b'\x01')
            + _chunk(b'PLTE', _PALETTE)
            + _chunk(b'IDAT', zlib.compress(bytes(raw), 9))
            + _chunk(b'IEND', b''))
