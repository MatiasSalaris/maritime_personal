"""CLI: segment MLS grid into connected regions (suited to tubes/conduits); export XYZ."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.io_xyz import load_xyz
from seabed.viz import save_raster_npy

from models.mls.mls_extract import (
    assign_xyz_labels,
    load_mls_run,
    save_clustered_xyz,
    save_clusters_json,
    save_labels_png,
    save_split_cluster_xyz,
    segment_residual_raster,
)


def _m_to_disk_radius_px(m: float | None, res: float) -> int:
    if m is None or m <= 0:
        return 0
    return max(1, int(round(float(m) / res)))


def main() -> None:
    p = argparse.ArgumentParser(
        description="Extract objects from MLS: 8-connected high-residual regions (tubes, conduits, blobs)"
    )
    p.add_argument("xyz", type=Path, help="ASCII XYZ path (same scan used for MLS)")
    p.add_argument(
        "--mls-dir",
        type=Path,
        required=True,
        help="Directory containing mls_residual.npy and extent.json",
    )
    p.add_argument("--out", type=Path, required=True, help="Output directory")
    p.add_argument(
        "--candidate-percentile",
        type=float,
        default=88.0,
        metavar="P",
        help="If not using --absolute-cut: keep cells at/above P-th percentile of finite MLS (default: %(default)s)",
    )
    p.add_argument(
        "--residual-floor",
        type=float,
        default=0.0,
        metavar="R",
        help="Always require residual >= R in addition to the level from percentile or --absolute-cut (default: %(default)s)",
    )
    p.add_argument(
        "--absolute-cut",
        type=float,
        default=None,
        metavar="S",
        help="If set, ignore percentile; use level = max(R, S) for candidate cells",
    )
    p.add_argument(
        "--open-m",
        type=float,
        default=None,
        help="Optional opening radius in metres (removes small isolated specks before grouping)",
    )
    p.add_argument(
        "--open-px",
        type=int,
        default=None,
        help="Opening disk radius in pixels (overrides --open-m)",
    )
    p.add_argument(
        "--close-m",
        type=float,
        default=None,
        help="Optional closing radius in metres (bridges small gaps along linear conduits)",
    )
    p.add_argument(
        "--close-px",
        type=int,
        default=None,
        help="Closing disk radius in pixels (overrides --close-m)",
    )
    p.add_argument(
        "--min-area-m2",
        type=float,
        default=None,
        help="Drop regions smaller than this area (m²)",
    )
    p.add_argument(
        "--min-cells",
        type=int,
        default=None,
        help="Drop regions with fewer than this many cells",
    )
    p.add_argument(
        "--split-dir",
        type=Path,
        default=None,
        help="Optional directory for object_001.xyz, ... per cluster",
    )
    p.add_argument("--no-png", action="store_true", help="Skip labels_debug.png")

    args = p.parse_args()

    score, extent = load_mls_run(args.mls_dir)
    res = extent.resolution

    open_px = 0
    if args.open_px is not None:
        open_px = max(0, int(args.open_px))
    elif args.open_m is not None:
        open_px = _m_to_disk_radius_px(args.open_m, res)

    close_px = 0
    if args.close_px is not None:
        close_px = max(0, int(args.close_px))
    elif args.close_m is not None:
        close_px = _m_to_disk_radius_px(args.close_m, res)

    labels, records = segment_residual_raster(
        score,
        extent,
        candidate_percentile=args.candidate_percentile,
        residual_floor=args.residual_floor,
        absolute_cut=args.absolute_cut,
        open_px=open_px,
        close_px=close_px,
        min_area_m2=args.min_area_m2,
        min_cells=args.min_cells,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    save_raster_npy(labels, args.out / "labels.npy")

    params = {
        "method": "connected_components",
        "mls_dir": str(args.mls_dir),
        "candidate_percentile": args.candidate_percentile,
        "residual_floor": args.residual_floor,
        "absolute_cut": args.absolute_cut,
        "open_px": open_px,
        "close_px": close_px,
        "min_area_m2": args.min_area_m2,
        "min_cells": args.min_cells,
    }
    save_clusters_json(args.out / "clusters.json", records, extra=params)

    if not args.no_png:
        save_labels_png(
            labels,
            args.out / "labels_debug.png",
            title="MLS objects (8-connected regions)",
        )

    xyz = load_xyz(args.xyz)
    cids = assign_xyz_labels(xyz, labels, extent)
    save_clustered_xyz(args.out / "clustered.xyz", xyz, cids)

    if args.split_dir is not None:
        save_split_cluster_xyz(args.split_dir, xyz, cids)


if __name__ == "__main__":
    main()
