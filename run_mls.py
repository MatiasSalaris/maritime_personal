"""CLI: MLS-style local plane residuals on downsampled points."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.grid import rasterize_xyz
from seabed.io_xyz import load_xyz
from seabed.viz import extent_dict, save_raster_npy, save_score_png, save_sidecar_json

from models.mls.mls_residual import run_mls_residual


def main() -> None:
    p = argparse.ArgumentParser(description="MLS local plane residual map")
    p.add_argument("xyz", type=Path, help="ASCII XYZ path")
    p.add_argument("--resolution", type=float, default=1.0, help="Grid cell size (m)")
    p.add_argument("--out", type=Path, default=Path("output/mls"), help="Output directory")
    p.add_argument("--voxel", type=float, default=0.5, help="Voxel size for downsampling (m)")
    p.add_argument("--radius", type=float, default=None, help="Neighborhood radius (m); default 2*voxel")
    p.add_argument("--knn", type=int, default=40, help="Max neighbors in radius")
    args = p.parse_args()

    xyz = load_xyz(args.xyz)
    grid = rasterize_xyz(xyz, args.resolution)
    out = run_mls_residual(
        xyz,
        grid,
        voxel_size=args.voxel,
        search_radius=args.radius,
        knn=args.knn,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    xmax = grid.xmin + grid.nx * grid.resolution
    ymax = grid.ymin + grid.ny * grid.resolution
    meta = extent_dict(grid.xmin, xmax, grid.ymin, ymax, grid.resolution, {"method": "mls"})

    save_raster_npy(out.score_raster, args.out / "mls_residual.npy")
    save_sidecar_json(args.out / "extent.json", meta)
    save_score_png(
        out.score_raster,
        args.out / "mls_residual.png",
        dem=grid.z_mean,
        title="MLS local plane residual (max per cell)",
    )


if __name__ == "__main__":
    main()
