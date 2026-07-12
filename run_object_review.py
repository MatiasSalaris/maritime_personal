"""CLI: export 3D crops and highlighted views from SAM2 labels."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from seabed.io_xyz import load_xyz

from models.object_review.object_review import export_review_objects, load_extent


def main() -> None:
    p = argparse.ArgumentParser(
        description="Map 2D labels back to XYZ and export 3D crops/highlight views"
    )
    p.add_argument("xyz", type=Path, help="Original ASCII XYZ scan")
    p.add_argument("--labels", type=Path, required=True, help="labels.npy from SAM2 output")
    p.add_argument("--extent", type=Path, required=True, help="extent.json from the MLS run")
    p.add_argument("--out", type=Path, required=True, help="Output directory")
    p.add_argument("--ids", type=int, nargs="+", default=None, help="Optional label ids to export")
    p.add_argument("--margin-m", type=float, default=2.0, help="XY crop margin around each object")
    p.add_argument("--z-padding-m", type=float, default=1.0, help="Z crop padding around each object")
    p.add_argument(
        "--max-render-points",
        type=int,
        default=80_000,
        help="Max context points per rendered PNG; object points are always kept",
    )
    p.add_argument("--no-png", action="store_true", help="Skip top/front/side PNG views")
    args = p.parse_args()

    xyz = load_xyz(args.xyz)
    labels = np.load(args.labels)
    extent = load_extent(args.extent)

    records = export_review_objects(
        xyz,
        labels,
        extent,
        args.out,
        ids=args.ids,
        margin_m=args.margin_m,
        z_padding_m=args.z_padding_m,
        max_render_points=args.max_render_points,
        save_png=not args.no_png,
    )
    print(f"Exported {len(records)} object review crop(s) to {args.out}")


if __name__ == "__main__":
    main()

