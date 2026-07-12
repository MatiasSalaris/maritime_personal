"""Progressive TIN densification (PTD-style): iterative ground TIN + vertical residuals."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import Delaunay, QhullError

from seabed.grid import GridRaster


@dataclass
class PTDResult:
    z_tri: np.ndarray
    """Piecewise-linear TIN surface on grid cell centers (ny, nx)."""
    elevated_residual: np.ndarray
    """z_obs - z_tri (positive ≈ objects above fitted seabed)."""
    depression_hint: np.ndarray
    """Morphological roof minus z_obs (same spirit as PMF depression helper)."""
    seed_count_final: int
    iterations_done: int


def _cell_minimum_points(xyz: np.ndarray, resolution: float) -> np.ndarray:
    """One point per XY cell = argmin Z (lowest echo per coarse bin)."""
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    xmin, ymin = float(x.min()), float(y.min())
    xmax, ymax = float(x.max()), float(y.max())
    nx = max(1, int(np.ceil((xmax - xmin) / resolution)))
    ny = max(1, int(np.ceil((ymax - ymin) / resolution)))
    ix = np.floor((x - xmin) / resolution).astype(np.int64)
    iy = np.floor((y - ymin) / resolution).astype(np.int64)
    ix = np.clip(ix, 0, nx - 1)
    iy = np.clip(iy, 0, ny - 1)
    lin = ix + nx * iy
    order = np.lexsort((z, lin))
    lin_s = lin[order]
    xyz_s = xyz[order]
    first = np.concatenate([[True], lin_s[1:] != lin_s[:-1]])
    return xyz_s[first]


def _build_interp(
    seeds: np.ndarray, rng: np.random.Generator
) -> LinearNDInterpolator | None:
    if seeds.shape[0] < 3:
        return None
    xy = seeds[:, :2].astype(np.float64)
    z = seeds[:, 2].astype(np.float64)
    try:
        Delaunay(xy)
    except QhullError:
        xy = xy + rng.normal(0, 1e-5, size=xy.shape)
    try:
        return LinearNDInterpolator(xy, z, fill_value=np.nan)
    except Exception:
        return None


def _subsample(xyz: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    if xyz.shape[0] <= n:
        return xyz
    idx = rng.choice(xyz.shape[0], size=n, replace=False)
    return xyz[idx]


def run_ptd(
    xyz: np.ndarray,
    grid: GridRaster,
    *,
    coarse_seed_resolution: float = 5.0,
    dh_max: float = 0.35,
    max_iterations: int = 8,
    max_seeds: int = 25000,
    max_eval_points: int = 350000,
    max_new_per_iter: int = 8000,
    z_field: str = "z_min",
) -> PTDResult:
    """
    LAStools-inspired progressive TIN densification (simplified):

    1. Seed TIN from lowest point per coarse XY cell.
    2. Repeatedly: interpolate seabed Z from the Delaunay triangulation of seeds;
       points within vertical ``dh_max`` of that surface are merged as new vertices
       (subsampled); rebuild until budget or stagnation.

    Final surface is evaluated on **grid cell centres** and compared to ``z_field``
    (``z_min`` or ``z_mean``).
    """
    rng = np.random.default_rng(42)

    seeds = _cell_minimum_points(xyz, coarse_seed_resolution)
    if seeds.shape[0] > max_seeds // 2:
        seeds = seeds[rng.choice(seeds.shape[0], size=max_seeds // 2, replace=False)]

    xs = grid.xmin + (np.arange(grid.nx) + 0.5) * grid.resolution
    ys = grid.ymin + (np.arange(grid.ny) + 0.5) * grid.resolution
    cx, cy = np.meshgrid(xs, ys)
    grid_xy = np.column_stack([cx.ravel(), cy.ravel()])

    iterations_done = 0

    for it in range(max_iterations):
        iterations_done = it + 1
        interp = _build_interp(seeds, rng)
        if interp is None:
            break

        n_old = seeds.shape[0]
        sub = _subsample(xyz, min(max_eval_points, xyz.shape[0]), rng)
        z_hat = interp(sub[:, 0], sub[:, 1])
        ok = np.isfinite(z_hat) & np.isfinite(sub[:, 2])
        dz = sub[:, 2] - z_hat
        cand = sub[ok & (dz <= dh_max)]
        if cand.shape[0] == 0:
            break

        cand = _subsample(cand, min(max_new_per_iter, cand.shape[0]), rng)
        merged = np.vstack([seeds, cand])
        if merged.shape[0] > max_seeds:
            merged = merged[rng.choice(merged.shape[0], size=max_seeds, replace=False)]

        added = merged.shape[0] - n_old
        seeds = merged
        if added < max(8, int(0.002 * max(1, n_old))):
            break

    interp_final = _build_interp(seeds, rng)
    z_obs = getattr(grid, z_field).copy()
    valid = grid.count > 0

    if interp_final is None:
        z_tri = np.full_like(z_obs, np.nan, dtype=np.float64)
    else:
        z_tri = interp_final(grid_xy[:, 0], grid_xy[:, 1]).reshape(grid.ny, grid.nx)

    elevated = np.where(valid & np.isfinite(z_tri), z_obs - z_tri, np.nan)

    med = float(np.nanmedian(z_obs[valid])) if np.any(valid) else 0.0
    z_fill = np.where(valid, z_obs, med)
    roof = ndimage.grey_closing(np.nan_to_num(z_fill, nan=med), size=(7, 7))
    roof = np.where(valid, roof, np.nan)
    depression = np.where(valid, roof - z_obs, np.nan)

    return PTDResult(
        z_tri=z_tri,
        elevated_residual=elevated,
        depression_hint=depression,
        seed_count_final=int(seeds.shape[0]),
        iterations_done=iterations_done,
    )
