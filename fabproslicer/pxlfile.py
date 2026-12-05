"""Read and write FabPro .pxl archives (ZIP 'Store' entries + ZipCrypto)."""
import io
import struct
import random
import time
import zipfile

from .config import KEYS
from .crypto import ZipCrypt, crc32


def _dos_datetime():
    t = time.localtime()
    dostime = ((t.tm_hour << 11) | (t.tm_min << 5) | (t.tm_sec // 2)) & 0xffff
    dosdate = (((t.tm_year - 1980) << 9) | (t.tm_mon << 5) | t.tm_mday) & 0xffff
    return dostime, dosdate


def write(entries):
    """Build a .pxl byte string.

    entries: list of (name, plaintext_bytes, internal_attr). Each entry is stored
    uncompressed and ZipCrypto-encrypted with a 12-byte header (last byte = CRC>>24).
    """
    dostime, dosdate = _dos_datetime()
    out = io.BytesIO()
    central = []
    offset = 0
    for name, data, internal_attr in entries:
        nb = name.encode('cp437')
        crc = crc32(data) & 0xffffffff
        header = bytes(random.getrandbits(8) for _ in range(11)) + bytes([(crc >> 24) & 0xff])
        enc = ZipCrypt(KEYS).encrypt(header + data)
        csize = len(enc)
        local = struct.pack('<IHHHHHIIIHH', 0x04034b50, 20, 0x0001, 0, dostime, dosdate,
                            crc, csize, len(data), len(nb), 0)
        out.write(local); out.write(nb); out.write(enc)
        central.append((nb, crc, csize, len(data), offset, internal_attr))
        offset += len(local) + len(nb) + csize

    cd_start = offset
    for nb, crc, csize, usize, hoff, internal_attr in central:
        ch = struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 20, 20, 0x0001, 0, dostime, dosdate,
                         crc, csize, usize, len(nb), 0, 0, 0, internal_attr, 0, hoff)
        out.write(ch); out.write(nb); offset += len(ch) + len(nb)

    out.write(struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(central), len(central),
                          offset - cd_start, cd_start, 0))
    return out.getvalue()


def read(data):
    """Decrypt a .pxl. Returns (layers: list[png bytes], manifest_text: str)."""
    zf = zipfile.ZipFile(io.BytesIO(data))
    buf = memoryview(data)
    layers = []
    manifest = ''
    for zi in zf.infolist():
        off = zi.header_offset
        name_len, extra_len = struct.unpack('<HH', buf[off + 26:off + 30])
        start = off + 30 + name_len + extra_len
        payload = ZipCrypt(KEYS).decrypt(bytes(buf[start:start + zi.compress_size]))[12:]
        if zi.filename.lower().endswith('.inf'):
            manifest = payload.decode('latin1', 'replace')
        else:
            layers.append(payload)
    return layers, manifest
