"""The three deterministic obfuscated-name streams, loaded from data/.

3D Sprint assigns image names from three fixed, globally-identical streams, each
indexed by its image type's layer index:

    BASE_NAMES[j]     -> j-th base-support image
    PART_NAMES[k]     -> k-th part layer
    SUPPORT_NAMES[k]  -> support image for part layer k

Using any other name makes the reader reject the file. The streams were harvested
from real slices; see README for coverage limits.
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
