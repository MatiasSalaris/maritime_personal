"""CLI: PMF on XYZ → elevated / depression rasters + PNG."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.grid import rasterize_xyz
from seabed.io_xyz import load_xyz
from seabed.viz import extent_dict, save_raster_npy, save_score_png, save_sidecar_json

from models.pmf.pmf_filter import run_pmf


def main() -> None:
    p = argparse.ArgumentParser(description="Progressive morphological filtering on seabed DEM")
    p.add_argument("xyz", type=Path, help="ASCII XYZ path")
    p.add_argument("--resolution", type=float, default=1.0, help="Grid cell size (m)")
    p.add_argument("--out", type=Path, default=Path("output/pmf"), help="Output directory")
    p.add_argument("--closing", type=int, default=15, help="Closing window for depression (px, odd)")
    args = p.parse_args()

    xyz = load_xyz(args.xyz)
    grid = rasterize_xyz(xyz, args.resolution)
    result = run_pmf(grid, closing_window_px=args.closing)

    args.out.mkdir(parents=True, exist_ok=True)
    xmax = grid.xmin + grid.nx * grid.resolution
    ymax = grid.ymin + grid.ny * grid.resolution
    meta = extent_dict(grid.xmin, xmax, grid.ymin, ymax, grid.resolution, {"method": "pmf"})

    np_elev = args.out / "pmf_elevated_residual.npy"
    np_dep = args.out / "pmf_depression_depth.npy"
    save_raster_npy(result.elevated_residual, np_elev)
    save_raster_npy(result.depression_depth, np_dep)
    save_sidecar_json(args.out / "extent.json", meta)

    save_score_png(
        result.elevated_residual,
        args.out / "pmf_elevated.png",
        dem=result.z_dem,
        title="PMF elevated residual (z - ground)",
    )
    save_score_png(
        result.depression_depth,
        args.out / "pmf_depression.png",
        dem=result.z_dem,
        cmap="viridis",
        title="PMF depression depth (closing - z)",
    )


if __name__ == "__main__":
    main()
