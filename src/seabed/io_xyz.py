"""ASCII XYZ loading with optional crop and dtype conversion."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np


def load_xyz(
    path: str | Path,
    dtype: np.dtype = np.float64,
    bbox: Tuple[float, float, float, float] | None = None,
) -> np.ndarray:
    """
    Load space-separated XYZ rows into shape (N, 3).

    bbox: optional (xmin, xmax, ymin, ymax); rows outside are dropped after load.
    """
    path = Path(path)
    data = np.loadtxt(path, dtype=dtype)
    if data.ndim == 1:
        data = data.reshape(1, -1)
    if data.shape[1] < 3:
        raise ValueError(f"Expected at least 3 columns, got {data.shape[1]}")
    data = data[:, :3]
    if bbox is not None:
        xmin, xmax, ymin, ymax = bbox
        m = (
            (data[:, 0] >= xmin)
            & (data[:, 0] <= xmax)
            & (data[:, 1] >= ymin)
            & (data[:, 1] <= ymax)
        )
        data = data[m]
    return np.ascontiguousarray(data)
