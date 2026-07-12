"""Raster visualization: PNG + JSON sidecar for extent (no CRS)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np


def hillshade(dem: np.ndarray, azimuth: float = 315.0, altitude: float = 45.0) -> np.ndarray:
    """Simple hillshade from DEM (nan allowed)."""
    dem = np.asarray(dem, dtype=np.float64)
    nan_mask = np.isnan(dem)
    dem_f = np.nan_to_num(dem, nan=np.nanmedian(dem))
    dy, dx = np.gradient(dem_f)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)
    az_rad = np.radians(azimuth)
    alt_rad = np.radians(altitude)
    shade = np.sin(alt_rad) * np.cos(slope) + np.cos(alt_rad) * np.sin(slope) * np.cos(az_rad - aspect)
    shade = np.clip(shade, 0, 1)
    shade[nan_mask] = np.nan
    return shade


def extent_dict(
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    resolution: float,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out = {
        "xmin": xmin,
        "xmax": xmax,
        "ymin": ymin,
        "ymax": ymax,
        "resolution": resolution,
    }
    if extra:
        out.update(extra)
    return out


def save_sidecar_json(path: Path | str, meta: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


def save_score_png(
    score: np.ndarray,
    out_png: Path | str,
    *,
    dem: np.ndarray | None = None,
    vmin: float | None = None,
    vmax: float | None = None,
    cmap: str = "turbo",
    title: str | None = None,
    hillshade_alpha: float = 0.35,
) -> None:
    """Overlay score raster on grayscale hillshade of dem (if provided)."""
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    score = np.asarray(score, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(10, 8))
    if dem is not None:
        hs = hillshade(dem)
        ax.imshow(hs, cmap="gray", origin="upper", alpha=1.0 - hillshade_alpha)
    finite = np.isfinite(score)
    if not np.any(finite):
        raise ValueError("score has no finite values")
    if vmin is None:
        vmin = float(np.nanpercentile(score[finite], 2))
    if vmax is None:
        vmax = float(np.nanpercentile(score[finite], 98))
    im = ax.imshow(
        score,
        cmap=cmap,
        origin="upper",
        vmin=vmin,
        vmax=vmax,
        alpha=0.85 if dem is not None else 1.0,
        interpolation="nearest",
    )
    plt.colorbar(im, ax=ax, fraction=0.046)
    if title:
        ax.set_title(title)
    ax.set_xticks([])
    ax.set_yticks([])
    plt.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)


def save_raster_npy(arr: np.ndarray, path: Path | str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, arr)
