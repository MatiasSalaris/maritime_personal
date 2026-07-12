"""Export 3D crops and highlighted views from 2D label rasters."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np

from models.mls.mls_extract import ExtentInfo, assign_xyz_labels


@dataclass
class ReviewObject:
    id: int
    object_points: int
    crop_points: int
    bbox_xyz: tuple[float, float, float, float, float, float]
    crop_bbox_xyz: tuple[float, float, float, float, float, float]


def load_extent(path: Path) -> ExtentInfo:
    with open(path, encoding="utf-8") as f:
        raw: dict[str, Any] = json.load(f)
    return ExtentInfo(
        xmin=float(raw["xmin"]),
        xmax=float(raw["xmax"]),
        ymin=float(raw["ymin"]),
        ymax=float(raw["ymax"]),
        resolution=float(raw["resolution"]),
    )


def export_review_objects(
    xyz: np.ndarray,
    labels: np.ndarray,
    extent: ExtentInfo,
    out_dir: Path,
    *,
    ids: list[int] | None,
    margin_m: float,
    z_padding_m: float,
    max_render_points: int,
    save_png: bool,
) -> list[ReviewObject]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    point_labels = assign_xyz_labels(xyz, labels, extent)
    label_ids = ids if ids is not None else sorted(int(v) for v in np.unique(labels) if v > 0)
    records: list[ReviewObject] = []

    for label_id in label_ids:
        object_mask = point_labels == label_id
        if not np.any(object_mask):
            continue

        object_xyz = xyz[object_mask]
        xmin, xmax, ymin, ymax, zmin, zmax = _bbox_xyz(object_xyz)
        crop_bbox = (
            xmin - margin_m,
            xmax + margin_m,
            ymin - margin_m,
            ymax + margin_m,
            zmin - z_padding_m,
            zmax + z_padding_m,
        )
        crop_mask = _inside_bbox(xyz, crop_bbox)
        crop_xyz = xyz[crop_mask]
        crop_labels = point_labels[crop_mask]
        crop_object_mask = crop_labels == label_id

        prefix = out_dir / f"object_{label_id:03d}"
        np.savetxt(prefix.with_name(prefix.name + "_crop.xyz"), crop_xyz[:, :3], fmt="%.6f %.6f %.6f")
        np.savetxt(
            prefix.with_name(prefix.name + "_object.xyz"),
            object_xyz[:, :3],
            fmt="%.6f %.6f %.6f",
        )
        save_highlight_ply(prefix.with_name(prefix.name + "_highlight.ply"), crop_xyz, crop_object_mask)

        if save_png:
            save_projection_png(
                prefix.with_name(prefix.name + "_top.png"),
                crop_xyz,
                crop_object_mask,
                axes=(0, 1),
                labels=("X", "Y"),
                title=f"Object {label_id:03d} top",
                max_points=max_render_points,
            )
            save_projection_png(
                prefix.with_name(prefix.name + "_front.png"),
                crop_xyz,
                crop_object_mask,
                axes=(0, 2),
                labels=("X", "Z"),
                title=f"Object {label_id:03d} front",
                max_points=max_render_points,
            )
            save_projection_png(
                prefix.with_name(prefix.name + "_side.png"),
                crop_xyz,
                crop_object_mask,
                axes=(1, 2),
                labels=("Y", "Z"),
                title=f"Object {label_id:03d} side",
                max_points=max_render_points,
            )
            save_3d_view_png(
                prefix.with_name(prefix.name + "_3q_ne.png"),
                crop_xyz,
                crop_object_mask,
                elev=28,
                azim=45,
                title=f"Object {label_id:03d} 3/4 NE",
                max_points=max_render_points,
            )
            save_3d_view_png(
                prefix.with_name(prefix.name + "_3q_nw.png"),
                crop_xyz,
                crop_object_mask,
                elev=28,
                azim=135,
                title=f"Object {label_id:03d} 3/4 NW",
                max_points=max_render_points,
            )
            save_3d_view_png(
                prefix.with_name(prefix.name + "_3q_low.png"),
                crop_xyz,
                crop_object_mask,
                elev=14,
                azim=45,
                title=f"Object {label_id:03d} low 3/4",
                max_points=max_render_points,
            )

        records.append(
            ReviewObject(
                id=label_id,
                object_points=int(object_xyz.shape[0]),
                crop_points=int(crop_xyz.shape[0]),
                bbox_xyz=(xmin, xmax, ymin, ymax, zmin, zmax),
                crop_bbox_xyz=crop_bbox,
            )
        )

    save_review_json(out_dir / "objects.json", records)
    return records


def save_highlight_ply(path: Path, xyz: np.ndarray, object_mask: np.ndarray) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    colors = np.full((xyz.shape[0], 3), (150, 150, 150), dtype=np.uint8)
    colors[object_mask] = (255, 40, 20)

    with open(path, "w", encoding="utf-8") as f:
        f.write("ply\n")
        f.write("format ascii 1.0\n")
        f.write(f"element vertex {xyz.shape[0]}\n")
        f.write("property float x\n")
        f.write("property float y\n")
        f.write("property float z\n")
        f.write("property uchar red\n")
        f.write("property uchar green\n")
        f.write("property uchar blue\n")
        f.write("end_header\n")
        for p, c in zip(xyz[:, :3], colors):
            f.write(f"{p[0]:.6f} {p[1]:.6f} {p[2]:.6f} {c[0]} {c[1]} {c[2]}\n")


def save_projection_png(
    path: Path,
    xyz: np.ndarray,
    object_mask: np.ndarray,
    *,
    axes: tuple[int, int],
    labels: tuple[str, str],
    title: str,
    max_points: int,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render_mask = _render_sample_mask(object_mask, max_points)

    context = render_mask & ~object_mask
    obj = object_mask
    a, b = axes

    fig, ax = plt.subplots(figsize=(8, 8))
    if np.any(context):
        ax.scatter(xyz[context, a], xyz[context, b], s=0.2, c="#8a8a8a", alpha=0.35)
    if np.any(obj):
        ax.scatter(xyz[obj, a], xyz[obj, b], s=0.6, c="#ff6a3d", alpha=0.45)
    ax.set_title(title)
    ax.set_xlabel(labels[0])
    ax.set_ylabel(labels[1])
    ax.set_aspect("equal", adjustable="box")
    plt.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def save_3d_view_png(
    path: Path,
    xyz: np.ndarray,
    object_mask: np.ndarray,
    *,
    elev: float,
    azim: float,
    title: str,
    max_points: int,
) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render_mask = _render_sample_mask(object_mask, max_points)

    context = render_mask & ~object_mask
    obj = object_mask

    fig = plt.figure(figsize=(9, 8))
    ax = fig.add_subplot(111, projection="3d")
    if np.any(context):
        ax.scatter(
            xyz[context, 0],
            xyz[context, 1],
            xyz[context, 2],
            s=0.2,
            c="#8a8a8a",
            alpha=0.25,
            depthshade=False,
        )
    if np.any(obj):
        ax.scatter(
            xyz[obj, 0],
            xyz[obj, 1],
            xyz[obj, 2],
            s=0.6,
            c="#ff6a3d",
            alpha=0.45,
            depthshade=False,
        )

    ax.view_init(elev=elev, azim=azim)
    ax.set_title(title)
    ax.set_xlabel("X")
    ax.set_ylabel("Y")
    ax.set_zlabel("Z")
    ax.set_box_aspect(_box_aspect(xyz))
    plt.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def save_review_json(path: Path, records: list[ReviewObject]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"objects": [asdict(r) for r in records]}, f, indent=2)


def _bbox_xyz(xyz: np.ndarray) -> tuple[float, float, float, float, float, float]:
    return (
        float(np.min(xyz[:, 0])),
        float(np.max(xyz[:, 0])),
        float(np.min(xyz[:, 1])),
        float(np.max(xyz[:, 1])),
        float(np.min(xyz[:, 2])),
        float(np.max(xyz[:, 2])),
    )


def _inside_bbox(
    xyz: np.ndarray,
    bbox: tuple[float, float, float, float, float, float],
) -> np.ndarray:
    xmin, xmax, ymin, ymax, zmin, zmax = bbox
    return (
        (xyz[:, 0] >= xmin)
        & (xyz[:, 0] <= xmax)
        & (xyz[:, 1] >= ymin)
        & (xyz[:, 1] <= ymax)
        & (xyz[:, 2] >= zmin)
        & (xyz[:, 2] <= zmax)
    )


def _render_sample_mask(object_mask: np.ndarray, max_points: int) -> np.ndarray:
    keep = np.zeros_like(object_mask, dtype=bool)
    context_idx = np.flatnonzero(~object_mask)
    if context_idx.size > max_points:
        step = int(np.ceil(context_idx.size / max_points))
        context_idx = context_idx[::step]
    keep[context_idx] = True
    keep[object_mask] = True
    return keep


def _box_aspect(xyz: np.ndarray) -> tuple[float, float, float]:
    span = np.ptp(xyz[:, :3], axis=0)
    span = np.maximum(span, 1e-6)
    return (float(span[0]), float(span[1]), float(span[2]))

