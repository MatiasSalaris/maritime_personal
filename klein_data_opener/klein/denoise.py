"""Clean a raw interferometric-bathy point cloud into a usable gridded surface.

The raw Klein cloud is dense but noisy: gross fliers (multipath / low-SNR phase
errors), within-cell scatter, thin unsupported swath edges, speckle, and small
gaps. Because the real seabed spans a wide depth range, filtering must be
**local**, not global. The pipeline, in order:

1. robust **median gridding** with a minimum point count per cell;
2. **local outlier rejection** (reject cells far from their neighbourhood
   median, iterated);
3. **small-island removal** (drop disconnected specks);
4. **small-hole fill** (interpolate gaps surrounded by data) for homogeneity;
5. light nan-aware **smoothing**.

The result is a regular, gap-light, denoised DEM — the same form as a finished
hydrographic grid product.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
from scipy import ndimage
from scipy.stats import binned_statistic_2d


@dataclass
class CleanGrid:
    """A cleaned gridded surface. ``z`` is (ny, nx) with NaN for empty cells."""

    z: np.ndarray
    xmin: float
    ymin: float
    resolution: float

    @property
    def mask(self) -> np.ndarray:
        return np.isfinite(self.z)

    def to_xyz(self) -> np.ndarray:
        """Return finite cells as (M, 3) cell-center X Y Z rows."""
        ny, nx = self.z.shape
        xs = self.xmin + (np.arange(nx) + 0.5) * self.resolution
        ys = self.ymin + (np.arange(ny) + 0.5) * self.resolution
        xx, yy = np.meshgrid(xs, ys)
        m = self.mask
        return np.column_stack([xx[m], yy[m], self.z[m]])


def grid_median(
    xyz: np.ndarray, resolution: float, min_count: int = 3
) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Bin points to a grid storing the **median** Z and point count per cell.

    Median is robust to up to ~50% outliers within a cell; cells with fewer than
    ``min_count`` points are discarded (NaN). Returns (z, count, xmin, ymin).
    """
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    xmin, ymin = float(x.min()), float(y.min())
    xmax, ymax = float(x.max()), float(y.max())
    nx = max(1, int(np.ceil((xmax - xmin) / resolution)))
    ny = max(1, int(np.ceil((ymax - ymin) / resolution)))
    rng = [[xmin, xmin + nx * resolution], [ymin, ymin + ny * resolution]]
    zmed = binned_statistic_2d(x, y, z, "median", bins=[nx, ny], range=rng)[0]
    cnt = binned_statistic_2d(x, y, z, "count", bins=[nx, ny], range=rng)[0]
    zmed = zmed.T  # -> (ny, nx)
    cnt = cnt.T.astype(np.int64)
    zmed[cnt < min_count] = np.nan
    return zmed, cnt, xmin, ymin


def _nan_median_filter(z: np.ndarray, size: int) -> np.ndarray:
    """Median of each cell's neighbourhood, ignoring NaNs (NaN where no data)."""
    out = np.full_like(z, np.nan)
    pad = size // 2
    zp = np.pad(z, pad, constant_values=np.nan)
    ny, nx = z.shape
    # gather neighbourhood windows via stride tricks
    from numpy.lib.stride_tricks import sliding_window_view

    win = sliding_window_view(zp, (size, size)).reshape(ny, nx, size * size)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)  # all-NaN windows
        out = np.nanmedian(win, axis=2)
    return out


def reject_local_outliers(
    z: np.ndarray, max_dev: float = 0.5, size: int = 5, iterations: int = 2
) -> np.ndarray:
    """Set to NaN any cell whose Z is > ``max_dev`` m from its local median.

    Iterated so that fliers do not corrupt the reference median of later passes.
    """
    out = z.copy()
    for _ in range(iterations):
        local = _nan_median_filter(out, size)
        dev = np.abs(out - local)
        out[dev > max_dev] = np.nan
    return out


def remove_small_islands(z: np.ndarray, min_size: int = 20) -> np.ndarray:
    """Drop connected clusters of valid cells smaller than ``min_size``."""
    mask = np.isfinite(z)
    labels, n = ndimage.label(mask)
    if n == 0:
        return z
    sizes = ndimage.sum(np.ones_like(labels), labels, index=np.arange(1, n + 1))
    small = np.where(sizes < min_size)[0] + 1
    out = z.copy()
    out[np.isin(labels, small)] = np.nan
    return out


def fill_small_holes(z: np.ndarray, max_hole: int = 8) -> np.ndarray:
    """Interpolate NaN gaps whose connected size <= ``max_hole`` cells.

    Large gaps (e.g. the nadir band, between-leg water) are left empty so we do
    not invent seabed where none was measured.
    """
    nan_mask = ~np.isfinite(z)
    if not nan_mask.any():
        return z
    holes, n = ndimage.label(nan_mask)
    if n == 0:
        return z
    sizes = ndimage.sum(np.ones_like(holes), holes, index=np.arange(1, n + 1))
    fillable = np.isin(holes, np.where(sizes <= max_hole)[0] + 1)
    if not fillable.any():
        return z
    out = z.copy()
    # nearest-valid-cell fill, restricted to the small holes
    idx = ndimage.distance_transform_edt(
        ~np.isfinite(z), return_distances=False, return_indices=True
    )
    filled = out[tuple(idx)]
    out[fillable] = filled[fillable]
    return out


def smooth(z: np.ndarray, sigma: float = 0.6) -> np.ndarray:
    """NaN-aware Gaussian smoothing (Gaussian-weighted local mean)."""
    if sigma <= 0:
        return z
    mask = np.isfinite(z).astype(float)
    filled = np.where(np.isfinite(z), z, 0.0)
    num = ndimage.gaussian_filter(filled, sigma, mode="constant")
    den = ndimage.gaussian_filter(mask, sigma, mode="constant")
    out = np.full_like(z, np.nan)
    valid = den > 1e-3
    out[valid] = num[valid] / den[valid]
    out[~np.isfinite(z)] = np.nan  # keep real gaps empty
    return out


def clean(
    xyz: np.ndarray,
    resolution: float = 0.25,
    *,
    min_count: int = 3,
    max_dev: float = 0.5,
    outlier_size: int = 5,
    outlier_iters: int = 2,
    min_island: int = 20,
    max_hole: int = 8,
    smooth_sigma: float = 0.6,
) -> tuple[CleanGrid, dict]:
    """Run the full cleaning pipeline; returns (CleanGrid, stats dict)."""
    z, cnt, xmin, ymin = grid_median(xyz, resolution, min_count)
    n0 = int(np.isfinite(z).sum())
    z = reject_local_outliers(z, max_dev, outlier_size, outlier_iters)
    n1 = int(np.isfinite(z).sum())
    z = remove_small_islands(z, min_island)
    n2 = int(np.isfinite(z).sum())
    z = fill_small_holes(z, max_hole)
    n3 = int(np.isfinite(z).sum())
    z = smooth(z, smooth_sigma)
    stats = {
        "input_points": int(len(xyz)),
        "cells_after_gridding": n0,
        "removed_local_outliers": n0 - n1,
        "removed_islands": n1 - n2,
        "filled_holes": n3 - n2,
        "final_cells": int(np.isfinite(z).sum()),
    }
    return CleanGrid(z=z, xmin=xmin, ymin=ymin, resolution=resolution), stats
