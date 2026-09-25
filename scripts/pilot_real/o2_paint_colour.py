"""O-2 (subtractive pigment mixing) paint colour calibration for the `paint_mixing` scene.

Owner review 2026-09-25: "O-2: have proper colors during mixing." The published clips washed
every pigment out (CIEDE2000 10-35 against the abstract): the AgX view transform, glossy paint
and a darkening texture ramp all desaturated and lightened the recovered RGB. This module is
used by that one scene only. It

* renders through Blender's `Khronos PBR Neutral` view (identity-like below ~0.76 linear,
  highlight shoulder above, so the white palette stays unclipped and the rest of the table
  keeps the published AgX tone to a mean of -3 levels), and
* SOLVES each paint albedo so the encoded pixel equals the abstract colour: the measured
  response of this scene is linear per element and channel (scene-linear = gain * albedo +
  offset, max residual 0.005, fitted on the grey-card probe `o2-cal-20260925`, bundle
  df1521134362...), and the view transform is inverted numerically through the same 57^3 LUT
  Blender applies.

Colours are always COPIED from the recovered abstract state (pigments and the per-frame
mixture); nothing here derives a mixture from a physical or shader blend.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

VIEW = dict(view_transform="Khronos PBR Neutral", look="None", exposure=0.0)

# (gain, offset) per element, scene-linear Rec.709 at exposure 0, central area of the element
# (highlights excluded), from the grey-card probe. Element keys match the measurement regions.
RESPONSE = {
    "dollop_L": ((2.2712, 2.26347, 2.18782), (0.03182, 0.03181, 0.03082)),
    "dollop_R": ((2.78421, 2.78552, 2.7069), (0.04181, 0.04113, 0.04171)),
    "label_L": ((1.74542, 1.75711, 1.71288), (0.00745, 0.00629, 0.00648)),
    "label_R": ((2.29328, 2.29328, 2.26971), (0.01132, 0.01132, 0.00949)),
    "zone": ((2.87368, 2.85834, 2.78568), (0.00845, 0.00838, 0.00846)),
}

_LUT = None


def _lut() -> np.ndarray:
    """The 57^3 PBR Neutral cube shipped with this Blender, indexed [b, g, r]."""
    global _LUT
    if _LUT is None:
        import bpy

        rel = Path("datafiles/colormanagement/luts/pbrNeutral.cube")
        roots = [bpy.utils.resource_path(kind) for kind in ("LOCAL", "SYSTEM", "USER")]
        path = next(Path(r) / rel for r in roots if r and (Path(r) / rel).exists())
        rows = [ln.split() for ln in path.read_text().splitlines()]
        vals = np.array(
            [[float(v) for v in r] for r in rows if len(r) == 3 and r[0][0] in "0123456789-."]
        )
        _LUT = vals.reshape(57, 57, 57, 3)
    return _LUT


def _tetra(u: np.ndarray) -> np.ndarray:
    """OCIO-style tetrahedral interpolation of the cube at allocation coords u (rgb, 0..1)."""
    lut = _lut()
    n = lut.shape[0] - 1
    p = np.clip(u, 0, 1) * n
    i = np.clip(np.floor(p).astype(int), 0, n - 1)
    r, g, b = p - i

    def c(dr: int, dg: int, db: int) -> np.ndarray:
        return lut[i[2] + db, i[1] + dg, i[0] + dr]

    if r >= g >= b:
        v1, v2, w = (1, 0, 0), (1, 1, 0), (r, g, b)
    elif r >= b > g:
        v1, v2, w = (1, 0, 0), (1, 0, 1), (r, b, g)
    elif b > r >= g:
        v1, v2, w = (0, 0, 1), (1, 0, 1), (b, r, g)
    elif g > r >= b:
        v1, v2, w = (0, 1, 0), (1, 1, 0), (g, r, b)
    elif g >= b > r:
        v1, v2, w = (0, 1, 0), (0, 1, 1), (g, b, r)
    else:
        v1, v2, w = (0, 0, 1), (0, 1, 1), (b, g, r)
    return (
        (1 - w[0]) * c(0, 0, 0) + (w[0] - w[1]) * c(*v1) + (w[1] - w[2]) * c(*v2)
        + w[2] * c(1, 1, 1)
    )


def _display_linear(x: np.ndarray) -> np.ndarray:
    """Scene-linear -> display-linear through the view (lg2 [-9, 10] allocation + cube)."""
    x = np.maximum(np.asarray(x, float) * 2.0 ** VIEW["exposure"], 2.0**-9)
    return np.clip(_tetra((np.log2(x) + 9) / 19), 0, 1)


def _srgb_to_linear(rgb) -> np.ndarray:
    c = np.asarray(rgb, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def scene_linear_for(rgb, lo=0.0, hi=np.inf) -> np.ndarray:
    """Scene-linear colour in [lo, hi] that the view encodes closest to the sRGB triple `rgb`.

    Damped fixed point with the element's reachable range applied inside the loop: the view's
    toe subtracts an offset set by the SMALLEST channel, so when one channel sits on its floor
    (the paint's specular sheen) the others must compensate rather than be solved alone.
    """
    t = _srgb_to_linear(rgb)
    x = np.clip(t + 1e-4, lo, hi)
    for _ in range(300):
        y = _display_linear(x)
        x = np.clip(x * ((t + 1e-5) / (y + 1e-5)) ** 0.7, lo, hi)
    return x


def albedo(rgb, element: str) -> tuple[float, float, float]:
    """Linear base colour that renders the element's central area as the sRGB triple `rgb`."""
    gain, offset = (np.array(v) for v in RESPONSE[element])
    x = scene_linear_for(rgb, lo=offset, hi=gain + offset)
    return tuple(float(v) for v in np.clip((x - offset) / gain, 0.0, 1.0))


def probe_grey(sample: str) -> float | None:
    """Grey-card calibration mode: a bundled `o2_grey_probe.json` maps sample -> linear grey."""
    probe = Path(__file__).with_name("o2_grey_probe.json")
    if not probe.exists():
        return None
    return float(json.loads(probe.read_text())[sample])
