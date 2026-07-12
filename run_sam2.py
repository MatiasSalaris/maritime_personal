"""CLI: segment 2D seabed images or MLS rasters with SAM 2."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.io_xyz import load_xyz
from seabed.viz import save_raster_npy

from models.mls.mls_extract import assign_xyz_labels, save_clustered_xyz, save_split_cluster_xyz
from models.sam2.sam2_segment import (
    generate_sam2_masks,
    load_image_rgb,
    load_mls_image,
    masks_to_labels,
    save_labels_png,
    save_masks_json,
)


def main() -> None:
    p = argparse.ArgumentParser(
        description="Segment 2D seabed images or MLS residual rasters using SAM 2 automatic masks"
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--image", type=Path, help="Input PNG/JPG image")
    src.add_argument("--mls-dir", type=Path, help="Directory containing mls_residual.npy and extent.json")
    p.add_argument("--out", type=Path, required=True, help="Output directory")
    p.add_argument("--checkpoint", type=Path, default=None, help="SAM 2 checkpoint path")
    p.add_argument("--config", type=Path, default=None, help="SAM 2 model config path")
    p.add_argument("--device", default=None, help="Torch device, e.g. cuda, cuda:0, or cpu")
    p.add_argument("--points-per-side", type=int, default=32, help="SAM 2 sampling density")
    p.add_argument("--pred-iou-thresh", type=float, default=0.88, help="SAM 2 mask quality threshold")
    p.add_argument(
        "--stability-score-thresh",
        type=float,
        default=0.95,
        help="SAM 2 stability score threshold",
    )
    p.add_argument(
        "--min-mask-region-area",
        type=int,
        default=0,
        help="SAM 2 internal small-region cleanup threshold in pixels",
    )
    p.add_argument("--min-area-px", type=int, default=0, help="Drop final masks smaller than this")
    p.add_argument("--mls-low-percentile", type=float, default=2.0, help="MLS normalization low clip")
    p.add_argument("--mls-high-percentile", type=float, default=98.0, help="MLS normalization high clip")
    p.add_argument("--xyz", type=Path, default=None, help="Optional XYZ scan to label using MLS extent")
    p.add_argument(
        "--split-dir",
        type=Path,
        default=None,
        help="Optional directory for object_001.xyz, ... per SAM 2 mask",
    )
    p.add_argument("--no-png", action="store_true", help="Skip labels_debug.png")
    p.add_argument("--validate-input", action="store_true", help="Load input and exit before SAM 2 inference")
    args = p.parse_args()

    extent = None
    if args.image is not None:
        image = load_image_rgb(args.image)
    else:
        image, extent = load_mls_image(
            args.mls_dir,
            low_percentile=args.mls_low_percentile,
            high_percentile=args.mls_high_percentile,
        )

    if args.validate_input:
        print(f"Loaded input image: shape={image.shape}, dtype={image.dtype}")
        if extent is not None:
            print(
                "Loaded MLS extent: "
                f"xmin={extent.xmin}, xmax={extent.xmax}, "
                f"ymin={extent.ymin}, ymax={extent.ymax}, resolution={extent.resolution}"
            )
        return

    if args.checkpoint is None or args.config is None:
        p.error("--checkpoint and --config are required unless --validate-input is used")

    masks = generate_sam2_masks(
        image,
        config=args.config,
        checkpoint=args.checkpoint,
        device=args.device,
        points_per_side=args.points_per_side,
        pred_iou_thresh=args.pred_iou_thresh,
        stability_score_thresh=args.stability_score_thresh,
        min_mask_region_area=args.min_mask_region_area,
    )
    labels, records = masks_to_labels(masks, image.shape[:2], min_area_px=args.min_area_px)

    args.out.mkdir(parents=True, exist_ok=True)
    save_raster_npy(labels, args.out / "labels.npy")
    save_masks_json(
        args.out / "masks.json",
        records,
        extra={
            "method": "sam2_automatic_mask_generator",
            "image": str(args.image) if args.image is not None else None,
            "mls_dir": str(args.mls_dir) if args.mls_dir is not None else None,
            "checkpoint": str(args.checkpoint),
            "config": str(args.config),
            "device": args.device,
            "points_per_side": args.points_per_side,
            "pred_iou_thresh": args.pred_iou_thresh,
            "stability_score_thresh": args.stability_score_thresh,
            "min_mask_region_area": args.min_mask_region_area,
            "min_area_px": args.min_area_px,
        },
    )

    if not args.no_png:
        save_labels_png(labels, args.out / "labels_debug.png", image=image, title="SAM 2 objects")

    if args.xyz is not None:
        if extent is None:
            raise ValueError("--xyz export requires --mls-dir so image pixels can be mapped to XY")
        xyz = load_xyz(args.xyz)
        cids = assign_xyz_labels(xyz, labels, extent)
        save_clustered_xyz(args.out / "clustered.xyz", xyz, cids)
        if args.split_dir is not None:
            save_split_cluster_xyz(args.split_dir, xyz, cids)


if __name__ == "__main__":
    main()

