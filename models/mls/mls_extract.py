"""Segment MLS residual rasters into objects; export labels to XYZ points."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage as ndi

# 8-connectivity so diagonal contacts join thin linear features.
_STRUCT8 = np.ones((3, 3), dtype=bool)


@dataclass
class ExtentInfo:
    xmin: float
    xmax: float
    ymin: float
    ymax: float
    resolution: float

    @property
    def nx_ny_from_extent(self) -> tuple[int, int]:
        nx = max(1, int(round((self.xmax - self.xmin) / self.resolution)))
        ny = max(1, int(round((self.ymax - self.ymin) / self.resolution)))
        return nx, ny


@dataclass
class ClusterRecord:
    id: int
    cell_count: int
    area_m2: float
    bbox: tuple[float, float, float, float]  # xmin, xmax, ymin, ymax
    max_residual: float
    mean_residual: float
    elongation: float
    source: str = "roughness"  # dominant channel: roughness | relief | ridge


def load_mls_run(mls_dir: Path) -> tuple[np.ndarray, ExtentInfo]:
    """Load ``mls_residual.npy`` and ``extent.json`` from a directory produced by ``run_mls.py``."""
    mls_dir = Path(mls_dir)
    npy_path = mls_dir / "mls_residual.npy"
    ext_path = mls_dir / "extent.json"
    if not npy_path.is_file():
        raise FileNotFoundError(f"Missing {npy_path}")
    if not ext_path.is_file():
        raise FileNotFoundError(f"Missing {ext_path}")

    score = np.load(npy_path)
    with open(ext_path, encoding="utf-8") as f:
        raw: dict[str, Any] = json.load(f)

    ext = ExtentInfo(
        xmin=float(raw["xmin"]),
        xmax=float(raw["xmax"]),
        ymin=float(raw["ymin"]),
        ymax=float(raw["ymax"]),
        resolution=float(raw["resolution"]),
    )

    ny, nx = score.shape
    nx_e, ny_e = ext.nx_ny_from_extent
    if nx != nx_e or ny != ny_e:
        raise ValueError(
            f"Raster shape ({ny}, {nx}) inconsistent with extent "
            f"(expected nx={nx_e}, ny={ny_e} for resolution {ext.resolution})."
        )

    return score, ext


def _disk_footprint(radius_px: int) -> np.ndarray:
    if radius_px <= 0:
        return np.ones((1, 1), dtype=bool)
    r = radius_px
    yy, xx = np.ogrid[-r : r + 1, -r : r + 1]
    return (xx * xx + yy * yy) <= r * r


def _percentile_mask(
    channel: np.ndarray | None,
    percentile: float,
    floor: float,
) -> np.ndarray | None:
    """Boolean mask of finite channel cells at/above a percentile (and a floor)."""
    if channel is None:
        return None
    fin = np.isfinite(channel)
    vals = channel[fin]
    if vals.size == 0:
        return np.zeros(channel.shape, dtype=bool)
    level = max(float(floor), float(np.nanpercentile(vals, percentile)))
    return np.asarray(fin & (channel >= level), dtype=bool)


def segment_residual_raster(
    score: np.ndarray,
    extent: ExtentInfo,
    *,
    candidate_percentile: float,
    residual_floor: float,
    absolute_cut: float | None,
    open_px: int,
    close_px: int,
    min_area_m2: float | None,
    min_cells: int | None,
    relief: np.ndarray | None = None,
    ridge: np.ndarray | None = None,
    relief_percentile: float = 96.0,
    relief_floor: float = 0.0,
    ridge_percentile: float = 97.0,
    ridge_floor: float = 0.0,
) -> tuple[np.ndarray, list[ClusterRecord]]:
    """
    Highlight objects using **8-connected regions** on the union of detection channels.

    Three complementary channels are combined (any that are provided):
    - **roughness** (``score``): MLS local-plane residual -> rock and sharp rims.
    - **relief**: depth below a smoothed trend -> fills smooth depressions/trenches.
    - **ridge**: Hessian valley response -> thin linear pipeline/trench cuts.

    Connected components follow **any shape**, so pipelines and trenches stay as single
    objects when cells touch on the grid (including diagonals). Each region is tagged with
    the channel that contributed the most cells (``ClusterRecord.source``).

    Pipeline:
    1. Per-channel candidate masks from a percentile (or absolute cut for roughness).
    2. **Opening** (``open_px``) removes speckle from the area channels (roughness/relief);
       the thin ridge channel is left intact, with optional **closing** (``close_px``).
    3. Union the masks, label connected components, drop regions below the size threshold.
    """
    finite = np.isfinite(score)
    vals = score[finite]
    if vals.size == 0 and relief is None and ridge is None:
        return np.zeros_like(score, dtype=np.int32), []

    if absolute_cut is not None:
        level = max(residual_floor, float(absolute_cut))
    else:
        cut = float(np.nanpercentile(vals, candidate_percentile)) if vals.size else np.inf
        level = max(residual_floor, cut)

    rough_mask = np.asarray(finite & (score >= level), dtype=bool)
    relief_mask = _percentile_mask(relief, relief_percentile, relief_floor)
    ridge_mask = _percentile_mask(ridge, ridge_percentile, ridge_floor)

    if open_px > 0:
        footprint = _disk_footprint(open_px)
        rough_mask = ndi.binary_opening(rough_mask, structure=footprint)
        if relief_mask is not None:
            relief_mask = ndi.binary_opening(relief_mask, structure=footprint)
    if close_px > 0:
        footprint = _disk_footprint(close_px)
        rough_mask = ndi.binary_closing(rough_mask, structure=footprint)
        if ridge_mask is not None:
            ridge_mask = ndi.binary_closing(ridge_mask, structure=footprint)

    channel_masks: dict[str, np.ndarray] = {"roughness": rough_mask}
    if relief_mask is not None:
        channel_masks["relief"] = relief_mask
    if ridge_mask is not None:
        channel_masks["ridge"] = ridge_mask

    mask = np.zeros(score.shape, dtype=bool)
    for cm in channel_masks.values():
        mask |= cm

    labeled, num = ndi.label(mask, structure=_STRUCT8)

    res = extent.resolution
    cell_area = res * res
    min_c = 1
    if min_cells is not None:
        min_c = max(min_c, int(min_cells))
    if min_area_m2 is not None and min_area_m2 > 0:
        min_c = max(min_c, int(np.ceil(min_area_m2 / cell_area)))

    stats: list[tuple] = []
    for lid in range(1, num + 1):
        m = labeled == lid
        count = int(np.count_nonzero(m))
        if count < min_c:
            continue
        source = max(channel_masks, key=lambda name: int(np.count_nonzero(channel_masks[name] & m)))
        residual_vals = score[m]
        residual_vals = residual_vals[np.isfinite(residual_vals)]
        if residual_vals.size:
            max_r = float(np.max(residual_vals))
            mean_r = float(np.mean(residual_vals))
        else:
            max_r = 0.0
            mean_r = 0.0
        iy, ix = np.nonzero(m)
        xs = extent.xmin + (ix.astype(np.float64) + 0.5) * res
        ys = extent.ymin + (iy.astype(np.float64) + 0.5) * res
        xmin_b, xmax_b = float(xs.min()), float(xs.max())
        ymin_b, ymax_b = float(ys.min()), float(ys.max())
        if count >= 2:
            xc = xs - xs.mean()
            yc = ys - ys.mean()
            cxx = float(np.mean(xc * xc))
            cyy = float(np.mean(yc * yc))
            cxy = float(np.mean(xc * yc))
            tr = cxx + cyy
            det = cxx * cyy - cxy * cxy
            disc = max(tr * tr / 4.0 - det, 0.0)
            lam1 = tr / 2.0 + np.sqrt(disc)
            lam2 = tr / 2.0 - np.sqrt(disc)
            elong = float(lam1 / (lam2 + 1e-12))
        else:
            elong = 1.0
        area_m2 = count * cell_area
        stats.append(
            (lid, count, area_m2, max_r, mean_r, elong, xmin_b, xmax_b, ymin_b, ymax_b, source)
        )

    stats.sort(key=lambda t: t[2], reverse=True)

    out = np.zeros_like(score, dtype=np.int32)
    records: list[ClusterRecord] = []
    new_id = 1
    for tup in stats:
        old_lid, count, area_m2, max_r, mean_r, elong, xmin_b, xmax_b, ymin_b, ymax_b, source = tup
        sel = labeled == old_lid
        out[sel] = new_id
        records.append(
            ClusterRecord(
                id=new_id,
                cell_count=count,
                area_m2=float(area_m2),
                bbox=(xmin_b, xmax_b, ymin_b, ymax_b),
                max_residual=max_r,
                mean_residual=mean_r,
                elongation=elong,
                source=source,
            )
        )
        new_id += 1

    return out, records


def assign_xyz_labels(
    xyz: np.ndarray,
    labels: np.ndarray,
    extent: ExtentInfo,
) -> np.ndarray:
    """Map each point's XY to a grid cell; return cluster id per point (0 if out of bounds)."""
    if xyz.ndim != 2 or xyz.shape[1] < 3:
        raise ValueError("xyz must have shape (N, 3) or more columns")
    ny, nx = labels.shape
    x = xyz[:, 0]
    y = xyz[:, 1]
    ix = np.floor((x - extent.xmin) / extent.resolution).astype(np.int64)
    iy = np.floor((y - extent.ymin) / extent.resolution).astype(np.int64)
    n = xyz.shape[0]
    out = np.zeros(n, dtype=np.int32)
    valid = (ix >= 0) & (ix < nx) & (iy >= 0) & (iy < ny)
    out[valid] = labels[iy[valid], ix[valid]]
    return out


def clusters_to_json_list(records: list[ClusterRecord]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for r in records:
        d = asdict(r)
        d["bbox"] = {"xmin": r.bbox[0], "xmax": r.bbox[1], "ymin": r.bbox[2], "ymax": r.bbox[3]}
        rows.append(d)
    return rows


def save_clusters_json(path: Path, records: list[ClusterRecord], extra: dict[str, Any] | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"clusters": clusters_to_json_list(records)}
    if extra:
        payload["params"] = extra
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def save_clustered_xyz(path: Path, xyz: np.ndarray, cluster_ids: np.ndarray) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    x = xyz[:, 0]
    y = xyz[:, 1]
    z = xyz[:, 2]
    block = np.column_stack([x, y, z, cluster_ids.astype(np.int32)])
    np.savetxt(path, block, fmt="%.6f %.6f %.6f %d")


def save_split_cluster_xyz(
    out_dir: Path,
    xyz: np.ndarray,
    cluster_ids: np.ndarray,
) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    max_id = int(cluster_ids.max())
    for cid in range(1, max_id + 1):
        m = cluster_ids == cid
        if not np.any(m):
            continue
        sub = xyz[m]
        p = out_dir / f"object_{cid:03d}.xyz"
        np.savetxt(p, sub[:, :3], fmt="%.6f %.6f %.6f")


def save_labels_png(
    labels: np.ndarray,
    out_png: Path,
    *,
    title: str | None = None,
) -> None:
    """Categorical visualization of integer labels (0 = dark gray background)."""
    import matplotlib.pyplot as plt

    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    lab = np.asarray(labels, dtype=np.int32)
    h, w = lab.shape
    max_id = int(lab.max())
    rgb = np.zeros((h, w, 3), dtype=np.float32)
    rgb[:, :] = (0.15, 0.15, 0.16)
    if max_id > 0:
        cmap = plt.colormaps["tab20"]
        for k in range(1, max_id + 1):
            m = lab == k
            if not np.any(m):
                continue
            c = np.asarray(cmap((k - 1) % 20 / 20.0))[:3]
            rgb[m] = c

    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(rgb, origin="upper", interpolation="nearest")
    if title:
        ax.set_title(title)
    ax.set_xticks([])
    ax.set_yticks([])
    plt.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)
