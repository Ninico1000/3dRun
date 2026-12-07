"""The three deterministic obfuscated-name streams, loaded from data/.

3D Sprint assigns image names from three fixed, globally-identical streams, each
indexed by its image type's layer index:

    BASE_NAMES[j]     -> j-th base-support image
    PART_NAMES[k]     -> k-th part layer
    SUPPORT_NAMES[k]  -> support image for part layer k

The reader does NOT validate these names (reverse-engineered: the generator uses
genuine randomness, so a verifier cannot recompute them). Any unique,
alphabet-legal name prints. These harvested streams are used for fidelity within
their range; make_unique_names() supplies valid names beyond it (unlimited height).
"""
import random

from .config import DATA_DIR, ALPHABET


def _load(filename):
    return [ln for ln in (DATA_DIR / filename).read_text().splitlines() if ln]


BASE_NAMES = _load("names_base.txt")          # base-support images
PART_NAMES = _load("names_part.txt")          # part layers
SUPPORT_NAMES = _load("names_support.txt")    # part-region (overhang) supports


def random_names(n, rng=random):
    """Unique random names from the alphabet. NOTE: these are NOT accepted by
    3D Sprint's verify; only for experiments."""
    seen = set()
    out = []
    while len(out) < n:
        s = ''.join(rng.choice(ALPHABET) for _ in range(25))
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def make_unique_names(n, used):
    """Return n unique 25-char alphabet-legal names not in `used` (updates `used`).

    Used for layers beyond the harvested streams. Names are not validated by the
    reader, so any unique, alphabet-legal label works.
    """
    out = []
    while len(out) < n:
        s = random.choice(ALPHABET[1:]) + ''.join(random.choice(ALPHABET) for _ in range(24))
        if s not in used:
            used.add(s)
            out.append(s)
    return out
