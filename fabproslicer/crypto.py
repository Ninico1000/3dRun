"""ZipCrypto (classic PKWARE) stream cipher and CRC-32, as used inside .pxl files.

One ZipCrypt instance encrypts/decrypts exactly one archive entry. The three
32-bit key registers are the same for every entry and are derived from the
built-in password (config.PXL_PASSWORD) via keys_from_password().
"""

from .config import PXL_PASSWORD

# CRC-32 lookup table (IEEE polynomial)
_CRC = [0] * 256
for _i in range(256):
    _c = _i
    for _ in range(8):
        _c = (_c >> 1) ^ (0xedb88320 if _c & 1 else 0)
    _CRC[_i] = _c


def crc32(buf):
    c = 0xffffffff
    for b in buf:
        c = _CRC[(c ^ b) & 0xff] ^ (c >> 8)
    return (c ^ 0xffffffff) & 0xffffffff


def _crc32_byte(crc, b):
    return (crc >> 8) ^ _CRC[(crc ^ b) & 0xff]


def keys_from_password(password):
    """Standard ZipCrypto key initialisation from an ASCII password."""
    k0, k1, k2 = 0x12345678, 0x23456789, 0x34567890
    for b in password.encode('latin1'):
        k0 = _crc32_byte(k0, b)
        k1 = (k1 + (k0 & 0xff)) & 0xffffffff
        k1 = (k1 * 134775813 + 1) & 0xffffffff
        k2 = _crc32_byte(k2, k1 >> 24)
    return (k0, k1, k2)


# The three key registers for every FabPro .pxl, derived from the built-in password.
KEYS = keys_from_password(PXL_PASSWORD)


class ZipCrypt:
    """Classic ZipCrypto keystream. Create one per entry; it is stateful."""

    def __init__(self, keys):
        self.k0, self.k1, self.k2 = keys

    def _update(self, plain_byte):
        self.k0 = _crc32_byte(self.k0, plain_byte)
        self.k1 = (self.k1 + (self.k0 & 0xff)) & 0xffffffff
        self.k1 = (self.k1 * 134775813 + 1) & 0xffffffff
        self.k2 = _crc32_byte(self.k2, self.k1 >> 24)

    def _keystream_byte(self):
        t = (self.k2 | 2) & 0xffff
        return ((t * (t ^ 1)) >> 8) & 0xff

    def encrypt(self, data):
        out = bytearray(len(data))
        for i, p in enumerate(data):
            out[i] = p ^ self._keystream_byte()
            self._update(p)
        return bytes(out)

    def decrypt(self, data):
        out = bytearray(len(data))
        for i, c in enumerate(data):
            p = c ^ self._keystream_byte()
            out[i] = p
            self._update(p)
        return bytes(out)
