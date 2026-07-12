"""Local plane / MLS-style residual: distance to best-fit plane in a neighborhood."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import open3d as o3d

from seabed.grid import GridRaster


@dataclass
class MLSResult:
    score_raster: np.ndarray
    z_reference: np.ndarray


def _point_plane_residual(neighbors: np.ndarray, query: np.ndarray) -> float:
    """Orthogonal distance from query to plane fitted to neighbors."""
    if neighbors.shape[0] < 4:
        return 0.0
    c = neighbors.mean(axis=0)
    x = neighbors - c
    _, _, vh = np.linalg.svd(x, full_matrices=False)
    n = vh[-1, :]
    nn = np.linalg.norm(n)
    if nn < 1e-12:
        return 0.0
    n = n / nn
    return float(np.abs(np.dot(query - c, n)))


def run_mls_residual(
    xyz: np.ndarray,
    grid: GridRaster,
    voxel_size: float = 0.5,
    search_radius: float | None = None,
    knn: int = 40,
) -> MLSResult:
    """
    Downsample points, compute MLS residual per query point, aggregate max per grid cell.

    search_radius defaults to 2 * voxel_size if None.
    """
    if search_radius is None:
        search_radius = max(2.0 * voxel_size, 0.5)

    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(xyz[:, :3].astype(np.float64))
    pcd = pcd.voxel_down_sample(voxel_size)
    pts = np.asarray(pcd.points, dtype=np.float64)
    zref = np.where(grid.count > 0, grid.z_mean, np.nan)
    score = np.full((grid.ny, grid.nx), np.nan, dtype=np.float64)

    if pts.shape[0] == 0:
        return MLSResult(score_raster=score, z_reference=zref)

    tree = o3d.geometry.KDTreeFlann(pcd)
    nx, ny = grid.nx, grid.ny
    res = grid.resolution

    for q in pts:
        [k, idx, _] = tree.search_radius_vector_3d(q, search_radius)
        if k < 4:
            continue
        idx = np.asarray(idx[:k], dtype=np.int64)[:knn]
        neigh = pts[idx]
        rel = _point_plane_residual(neigh, q)
        ix = int(np.floor((q[0] - grid.xmin) / res))
        iy = int(np.floor((q[1] - grid.ymin) / res))
        if 0 <= ix < nx and 0 <= iy < ny:
            cur = score[iy, ix]
            if np.isnan(cur):
                score[iy, ix] = rel
            else:
                score[iy, ix] = max(cur, rel)

    return MLSResult(score_raster=score, z_reference=zref)
