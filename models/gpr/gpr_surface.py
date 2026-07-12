"""GPR smooth baseline on grid cell centers; residual = observed Z - mean surface."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel, ConstantKernel

from seabed.grid import GridRaster


@dataclass
class GPRResult:
    z_obs: np.ndarray
    z_pred: np.ndarray
    residual: np.ndarray
    train_mask: np.ndarray


def run_gpr_surface(
    grid: GridRaster,
    z_field: str = "z_mean",
    max_train: int = 5000,
    random_state: int = 0,
    length_scale: float | None = None,
) -> GPRResult:
    """
    Fit GP on (x,y) -> z for valid cells. z_field: 'z_mean' or 'z_min'.
    If valid cells > max_train, subsample uniformly for training; predict on all valid.
    """
    z_obs = getattr(grid, z_field).copy()
    valid = grid.count > 0
    xs = grid.xmin + (np.arange(grid.nx) + 0.5) * grid.resolution
    ys = grid.ymin + (np.arange(grid.ny) + 0.5) * grid.resolution
    Xg, Yg = np.meshgrid(xs, ys)
    xy = np.column_stack([Xg[valid], Yg[valid]])
    zv = z_obs[valid]
    n = xy.shape[0]
    n_train = min(n, max_train)
    # sklearn GPR stores a dense n×n kernel during fit (~8 n² bytes); scales poorly past ~10–20k.
    _kern_gib = (n_train * n_train * 8) / (1024**3)
    if _kern_gib > 4.0:
        raise ValueError(
            f"Exact sklearn GPR would need ~{_kern_gib:.1f} GiB for a {n_train}×{n_train} kernel "
            f"(n_valid={n}, max_train={max_train}). Use a smaller --max-train (often 3k–10k); "
            "predictions still cover every grid cell. For much larger training sets, use sparse / "
            "inducing-point GP (e.g. GPyTorch), not dense sklearn GPR."
        )
    rng = np.random.default_rng(random_state)
    if n > max_train:
        idx = rng.choice(n, size=max_train, replace=False)
        xy_tr = xy[idx]
        z_tr = zv[idx]
    else:
        xy_tr = xy
        z_tr = zv

    xy_tr = np.asarray(xy_tr, dtype=np.float64)
    z_tr = np.asarray(z_tr, dtype=np.float64)

    # Normalize XY for numerical stability
    center = xy_tr.mean(axis=0)
    scale = xy_tr.std(axis=0)
    scale = np.where(scale < 1e-9, 1.0, scale)
    xy_n = (xy_tr - center) / scale
    xy_all_n = (np.column_stack([Xg.ravel(), Yg.ravel()]) - center) / scale

    ls = length_scale if length_scale is not None else 1.0
    kernel = ConstantKernel(1.0, (1e-3, 1e3)) * RBF(length_scale=ls, length_scale_bounds=(1e-2, 1e3))
    kernel += WhiteKernel(noise_level=1e-5, noise_level_bounds=(1e-8, 1e1))

    gp = GaussianProcessRegressor(kernel=kernel, n_restarts_optimizer=2, normalize_y=True)
    gp.fit(xy_n, z_tr)
    n_all = xy_all_n.shape[0]
    batch = 65536
    z_chunks = []
    for start in range(0, n_all, batch):
        chunk = xy_all_n[start : start + batch]
        z_chunks.append(gp.predict(chunk))
    z_pred_flat = np.concatenate(z_chunks, axis=0)
    z_pred = z_pred_flat.reshape(grid.ny, grid.nx)
    residual = np.where(valid, z_obs - z_pred, np.nan)
    return GPRResult(z_obs=z_obs, z_pred=z_pred, residual=residual, train_mask=valid)
