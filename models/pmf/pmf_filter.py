"""Progressive morphological filtering on a min-Z DEM for seabed vs elevated objects."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from seabed.grid import GridRaster


@dataclass
class PMFResult:
    z_dem: np.ndarray
    ground_surface: np.ndarray
    elevated_residual: np.ndarray
    closing_baseline: np.ndarray
    depression_depth: np.ndarray
    mask_valid: np.ndarray


def _fill_nan_for_morph(z: np.ndarray, mask_valid: np.ndarray) -> np.ndarray:
    fill = np.nanmedian(z[mask_valid]) if np.any(mask_valid) else 0.0
    out = np.where(mask_valid, z, fill)
    return out.astype(np.float64)


def progressive_opening_surface(z: np.ndarray, window_sizes_px: list[int]) -> np.ndarray:
    """Approximate low envelope via successive grey openings (Zhang-style coarse ground)."""
    z = np.asarray(z, dtype=np.float64)
    ground = np.full_like(z, np.inf)
    for w in window_sizes_px:
        w = max(3, int(w) | 1)
        fp = np.ones((w, w), dtype=np.float64)
        op = ndimage.grey_opening(z, footprint=fp)
        ground = np.minimum(ground, op)
    ground[~np.isfinite(ground)] = np.nanmedian(z)
    return ground


def run_pmf(
    grid: GridRaster,
    window_sizes_px: list[int] | None = None,
    closing_window_px: int = 15,
) -> PMFResult:
    """
    PMF on per-cell z_min. Produces:
    - ground_surface: progressive opening envelope (seabed trend)
    - elevated_residual: z_dem - ground (positive ≈ pipe, boulders)
    - depression_depth: closing_baseline - z_dem (positive ≈ dredging / trench)
    """
    z_dem = grid.z_min.copy()
    mask_valid = grid.count > 0
    if window_sizes_px is None:
        window_sizes_px = [3, 5, 9, 15, 25, 41]
    z_fill = _fill_nan_for_morph(z_dem, mask_valid)
    ground = progressive_opening_surface(z_fill, window_sizes_px)
    ground = np.where(mask_valid, ground, np.nan)
    elevated = np.where(mask_valid, z_dem - ground, np.nan)

    cw = max(3, int(closing_window_px) | 1)
    fp_c = np.ones((cw, cw), dtype=np.float64)
    baseline = ndimage.grey_closing(z_fill, footprint=fp_c)
    baseline = np.where(mask_valid, baseline, np.nan)
    depression = np.where(mask_valid, baseline - z_dem, np.nan)

    return PMFResult(
        z_dem=z_dem,
        ground_surface=ground,
        elevated_residual=elevated,
        closing_baseline=baseline,
        depression_depth=depression,
        mask_valid=mask_valid,
    )
