"""Build the .inf manifest from the template.

IMPORTANT: the manifest must use CRLF (\\r\\n) line endings. 3D Sprint's parser
aborts with "build file error, aborting" on Unix \\n endings. (This was the final
blocker during reverse engineering.)
"""
from .config import DATA_DIR, LAYER_MM

_TEMPLATE = (DATA_DIR / "inf_template.inf").read_bytes().decode('latin1')  # keeps CRLF; version-safe


def build(n_part, n_support, n_total, job, volume_in3=0.0):
    total_height = round(n_total * LAYER_MM / 25.4, 7)
    replacements = {
        'nTotalLayers': str(n_total),
        'nPartLayers': str(n_part),
        'nSupportLayers': str(n_support),
        'TotalHeight': f'{total_height}in',
        'VBFName': f'D:\\{job}.pxl',
        'MaterialVolume': f'{volume_in3}in3',
    }
    out = []
    for line in _TEMPLATE.splitlines():
        for key, value in replacements.items():
            if line.startswith(key + '='):
                line = key + '=' + value
                break
        out.append(line)
    return ('\r\n'.join(out) + '\r\n').encode('latin1')
