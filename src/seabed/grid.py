"""Rasterize planimetric XY into grid cells with Z statistics."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass
class GridRaster:
    """2D grid aligned with XY; origin at cell corners (lower-left of cell (0,0))."""

    xmin: float
    ymin: float
    resolution: float
    nx: int
    ny: int
    z_min: np.ndarray
    z_max: np.ndarray
    z_mean: np.ndarray
    count: np.ndarray

    def cell_centers_xy(self) -> tuple[np.ndarray, np.ndarray]:
        """Meshgrid of cell center coordinates, shape (ny, nx)."""
        xs = self.xmin + (np.arange(self.nx) + 0.5) * self.resolution
        ys = self.ymin + (np.arange(self.ny) + 0.5) * self.resolution
        return np.meshgrid(xs, ys)


def rasterize_xyz(
    xyz: np.ndarray,
    resolution: float,
    xmin: float | None = None,
    ymin: float | None = None,
    xmax: float | None = None,
    ymax: float | None = None,
) -> GridRaster:
    """
    Bin points into a regular XY grid; each cell stores min/max/mean Z and count.

    Empty cells have count 0 and z_* set to nan.
    """
    if xyz.shape[1] < 3:
        raise ValueError("xyz must have shape (N, 3)")
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    if xmin is None:
        xmin = float(np.min(x))
    if ymin is None:
        ymin = float(np.min(y))
    if xmax is None:
        xmax = float(np.max(x))
    if ymax is None:
        ymax = float(np.max(y))
    if resolution <= 0:
        raise ValueError("resolution must be positive")

    nx = max(1, int(np.ceil((xmax - xmin) / resolution)))
    ny = max(1, int(np.ceil((ymax - ymin) / resolution)))

    rng = [[xmin, xmin + nx * resolution], [ymin, ymin + ny * resolution]]

    z_min = stats.binned_statistic_2d(
        x, y, z, statistic="min", bins=[nx, ny], range=rng
    )[0]
    z_max = stats.binned_statistic_2d(
        x, y, z, statistic="max", bins=[nx, ny], range=rng
    )[0]
    z_mean = stats.binned_statistic_2d(
        x, y, z, statistic="mean", bins=[nx, ny], range=rng
    )[0]
    cnt = stats.binned_statistic_2d(
        x, y, z, statistic="count", bins=[nx, ny], range=rng
    )[0]

    z_min = np.asarray(z_min).T
    z_max = np.asarray(z_max).T
    z_mean = np.asarray(z_mean).T
    count = np.asarray(cnt).T.astype(np.int64)

    return GridRaster(
        xmin=xmin,
        ymin=ymin,
        resolution=resolution,
        nx=nx,
        ny=ny,
        z_min=z_min,
        z_max=z_max,
        z_mean=z_mean,
        count=count,
    )
