"""SAM 2 automatic segmentation for 2D seabed rasters/images."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np

from models.mls.mls_extract import ExtentInfo, load_mls_run


@dataclass
class MaskRecord:
    id: int
    area_px: int
    bbox_px: tuple[int, int, int, int]
    predicted_iou: float | None
    stability_score: float | None


def load_image_rgb(path: Path) -> np.ndarray:
    """Load an image as uint8 RGB."""
    img = mpimg.imread(path)
    arr = np.asarray(img)
    if arr.ndim == 2:
        arr = np.repeat(arr[:, :, None], 3, axis=2)
    elif arr.ndim == 3 and arr.shape[2] >= 3:
        arr = arr[:, :, :3]
    else:
        raise ValueError(f"Unsupported image shape: {arr.shape}")

    if np.issubdtype(arr.dtype, np.floating):
        arr = np.clip(arr, 0.0, 1.0) * 255.0
    else:
        arr = np.clip(arr, 0, 255)
    return arr.astype(np.uint8)


def load_mls_image(
    mls_dir: Path,
    *,
    low_percentile: float = 2.0,
    high_percentile: float = 98.0,
) -> tuple[np.ndarray, ExtentInfo]:
    """Load MLS residuals and normalize them into an RGB image for SAM 2."""
    score, extent = load_mls_run(mls_dir)
    finite = np.isfinite(score)
    if not np.any(finite):
        raise ValueError("MLS residual raster has no finite values")

    vals = score[finite]
    lo = float(np.nanpercentile(vals, low_percentile))
    hi = float(np.nanpercentile(vals, high_percentile))
    if hi <= lo:
        hi = lo + 1.0

    norm = np.zeros_like(score, dtype=np.float64)
    norm[finite] = np.clip((score[finite] - lo) / (hi - lo), 0.0, 1.0)
    gray = (norm * 255.0).astype(np.uint8)
    return np.repeat(gray[:, :, None], 3, axis=2), extent


def build_sam2_mask_generator(
    *,
    config: Path,
    checkpoint: Path,
    device: str | None,
    points_per_side: int,
    pred_iou_thresh: float,
    stability_score_thresh: float,
    min_mask_region_area: int,
):
    """Create SAM 2 automatic mask generator, importing SAM 2 only when needed."""
    try:
        from sam2.automatic_mask_generator import SAM2AutomaticMaskGenerator
        from sam2.build_sam import build_sam2
    except ImportError as exc:
        raise ImportError(
            "SAM 2 is not installed. Install it from the official repository, then retry."
        ) from exc

    model = build_sam2(_sam2_config_name(config), str(checkpoint), device=device)
    return SAM2AutomaticMaskGenerator(
        model,
        points_per_side=points_per_side,
        pred_iou_thresh=pred_iou_thresh,
        stability_score_thresh=stability_score_thresh,
        min_mask_region_area=min_mask_region_area,
    )


def generate_sam2_masks(
    image: np.ndarray,
    *,
    config: Path,
    checkpoint: Path,
    device: str | None,
    points_per_side: int,
    pred_iou_thresh: float,
    stability_score_thresh: float,
    min_mask_region_area: int,
) -> list[dict[str, Any]]:
    generator = build_sam2_mask_generator(
        config=config,
        checkpoint=checkpoint,
        device=device,
        points_per_side=points_per_side,
        pred_iou_thresh=pred_iou_thresh,
        stability_score_thresh=stability_score_thresh,
        min_mask_region_area=min_mask_region_area,
    )
    return list(generator.generate(image))


def _sam2_config_name(config: Path) -> str:
    """Hydra expects SAM 2 configs relative to the installed sam2 package."""
    config = Path(config)
    parts = config.parts
    if "configs" in parts:
        idx = parts.index("configs")
        return str(Path(*parts[idx:]))
    return str(config)


def masks_to_labels(
    masks: list[dict[str, Any]],
    shape: tuple[int, int],
    *,
    min_area_px: int = 0,
) -> tuple[np.ndarray, list[MaskRecord]]:
    """Convert SAM 2 masks to non-overlapping integer labels."""
    h, w = shape
    labels = np.zeros((h, w), dtype=np.int32)
    records: list[MaskRecord] = []

    def sort_key(mask: dict[str, Any]) -> tuple[float, float, int]:
        iou = float(mask.get("predicted_iou", 0.0) or 0.0)
        stability = float(mask.get("stability_score", 0.0) or 0.0)
        area = int(mask.get("area", 0) or 0)
        return (iou, stability, area)

    next_id = 1
    for mask in sorted(masks, key=sort_key, reverse=True):
        seg = np.asarray(mask["segmentation"], dtype=bool)
        if seg.shape != (h, w):
            raise ValueError(f"Mask shape {seg.shape} does not match image shape {(h, w)}")

        available = seg & (labels == 0)
        area_px = int(np.count_nonzero(available))
        if area_px < min_area_px:
            continue

        labels[available] = next_id
        bbox_raw = mask.get("bbox", [0, 0, 0, 0])
        bbox = tuple(int(v) for v in bbox_raw)
        records.append(
            MaskRecord(
                id=next_id,
                area_px=area_px,
                bbox_px=bbox,  # x, y, width, height
                predicted_iou=_optional_float(mask.get("predicted_iou")),
                stability_score=_optional_float(mask.get("stability_score")),
            )
        )
        next_id += 1

    return labels, records


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def save_masks_json(path: Path, records: list[MaskRecord], extra: dict[str, Any] | None = None) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"masks": [asdict(r) for r in records]}
    if extra:
        payload["params"] = extra
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def save_labels_png(
    labels: np.ndarray,
    out_png: Path,
    *,
    image: np.ndarray | None = None,
    title: str | None = None,
) -> None:
    out_png = Path(out_png)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    lab = np.asarray(labels, dtype=np.int32)
    rgb = np.zeros((*lab.shape, 3), dtype=np.float32)
    if image is not None:
        rgb = np.asarray(image[:, :, :3], dtype=np.float32) / 255.0
        rgb *= 0.35

    max_id = int(lab.max())
    if max_id > 0:
        cmap = plt.colormaps["tab20"]
        for label_id in range(1, max_id + 1):
            sel = lab == label_id
            if np.any(sel):
                rgb[sel] = np.asarray(cmap((label_id - 1) % 20 / 20.0))[:3]

    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(rgb, origin="upper", interpolation="nearest")
    if title:
        ax.set_title(title)
    ax.set_xticks([])
    ax.set_yticks([])
    plt.tight_layout()
    fig.savefig(out_png, dpi=150, bbox_inches="tight")
    plt.close(fig)

