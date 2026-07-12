"""Complementary detection channels derived from the DEM (relief + ridge/valley).

The MLS residual is a roughness/curvature signal: it lights up rock and sharp
break-of-slope rims, but it cannot fill smooth depressions (only their edges) or
highlight smooth low-relief linear features. These two channels recover those:

- ``relief_channel``: depth below a broad smoothed trend -> fills depressions/trenches.
- ``ridge_channel``: Hessian valley response -> thin linear trenches / pipeline cuts.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


def nan_aware_gaussian(a: np.ndarray, valid: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur that ignores invalid cells (normalized convolution)."""
    af = np.where(valid, a, 0.0).astype(np.float64)
    w = valid.astype(np.float64)
    num = ndi.gaussian_filter(af, sigma, mode="nearest")
    den = ndi.gaussian_filter(w, sigma, mode="nearest")
    out = np.full(a.shape, np.nan, dtype=np.float64)
    nz = den > 1e-6
    out[nz] = num[nz] / den[nz]
    return out


def _fill_invalid(dem: np.ndarray, valid: np.ndarray, sigma: float) -> np.ndarray:
    """Replace invalid cells with a locally smoothed estimate so derivatives behave."""
    filled = nan_aware_gaussian(dem, valid, sigma)
    return np.where(valid, dem, filled)


def relief_channel(
    dem: np.ndarray,
    valid: np.ndarray,
    sigma_cells: float,
) -> np.ndarray:
    """Depth below a broad smoothed trend (metres). Positive = depression below seabed.

    NaN outside the valid footprint.
    """
    dem_f = _fill_invalid(dem, valid, max(1.0, sigma_cells / 4.0))
    trend = nan_aware_gaussian(dem_f, valid, sigma_cells)
    relief = trend - dem_f
    return np.where(valid, relief, np.nan)


def ridge_channel(
    dem: np.ndarray,
    valid: np.ndarray,
    sigma_cells: float,
) -> np.ndarray:
    """Hessian valley response: high on thin, linear depressions (pipeline/trench cuts).

    Uses the largest-magnitude Hessian eigenvalue, gated by anisotropy so blobby
    (rough) areas are suppressed and only line-like structures survive. Scaled by
    ``sigma^2`` for scale-normalized response. NaN outside the valid footprint.
    """
    dem_f = _fill_invalid(dem, valid, max(1.0, sigma_cells))
    zs = ndi.gaussian_filter(dem_f, sigma_cells, mode="nearest")
    gy, gx = np.gradient(zs)
    gyy, _ = np.gradient(gy)
    gxy, gxx = np.gradient(gx)

    tr = gxx + gyy
    det = gxx * gyy - gxy * gxy
    disc = np.sqrt(np.maximum(tr * tr / 4.0 - det, 0.0))
    lam1 = tr / 2.0 + disc
    lam2 = tr / 2.0 - disc

    big = np.where(np.abs(lam1) >= np.abs(lam2), lam1, lam2)
    small = np.where(np.abs(lam1) >= np.abs(lam2), lam2, lam1)
    anisotropic = np.abs(big) > np.abs(small)
    # Concave-up (positive curvature) line -> trench / cut.
    valley = np.clip(big, 0.0, None) * anisotropic
    response = valley * (sigma_cells * sigma_cells)
    return np.where(valid, response, np.nan)
