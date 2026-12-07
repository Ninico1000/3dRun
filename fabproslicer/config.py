"""Central configuration and data-file locations."""
from pathlib import Path

# ---- projector / image geometry ----
W, H = 1920, 1080        # projector resolution (px)
PIX_MM = 0.065           # pixel pitch (mm) = 65 µm
LAYER_MM = 0.05          # layer thickness (mm) = 50 µm

# ---- ZipCrypto password: the built-in password 3D Sprint uses for every .pxl ----
# The key registers (0xfcc3aa1e, 0x19a04064, 0x7bdd612e) are derived from this
# password by the standard ZipCrypto key init (see crypto.keys_from_password).
PXL_PASSWORD = "3DS@Print_pxlSLA!Hybr1d"

# ---- obfuscated-name alphabet: printable ASCII minus Windows-illegal filename chars ----
_FORBIDDEN = set('"*/:<>?\\|')
ALPHABET = ''.join(chr(c) for c in range(0x20, 0x7f) if chr(c) not in _FORBIDDEN)

# ---- project layout ----
ROOT = Path(__file__).resolve().parent.parent   # project root (holds data/ and web/)
DATA_DIR = ROOT / "data"
WEB_DIR = ROOT / "web"

DEFAULT_PORT = 8777
