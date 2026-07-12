"""CLI: GPR residual surface on rasterized XYZ."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.grid import rasterize_xyz
from seabed.io_xyz import load_xyz
from seabed.viz import extent_dict, save_raster_npy, save_score_png, save_sidecar_json

from models.gpr.gpr_surface import run_gpr_surface


def main() -> None:
    p = argparse.ArgumentParser(description="GPR baseline surface and residuals")
    p.add_argument("xyz", type=Path, help="ASCII XYZ path")
    p.add_argument("--resolution", type=float, default=1.0, help="Grid cell size (m)")
    p.add_argument("--out", type=Path, default=Path("output/gpr"), help="Output directory")
    p.add_argument(
        "--max-train",
        type=int,
        default=5000,
        help="Max GP training cells (dense sklearn GPR: keep low, ~3k–15k; full grid still predicted)",
    )
    p.add_argument("--z-field", choices=("z_mean", "z_min"), default="z_mean")
    args = p.parse_args()

    xyz = load_xyz(args.xyz)
    grid = rasterize_xyz(xyz, args.resolution)
    out = run_gpr_surface(grid, z_field=args.z_field, max_train=args.max_train)

    args.out.mkdir(parents=True, exist_ok=True)
    xmax = grid.xmin + grid.nx * grid.resolution
    ymax = grid.ymin + grid.ny * grid.resolution
    meta = extent_dict(grid.xmin, xmax, grid.ymin, ymax, grid.resolution, {"method": "gpr"})

    save_raster_npy(out.residual, args.out / "gpr_residual.npy")
    save_sidecar_json(args.out / "extent.json", meta)
    save_score_png(
        out.residual,
        args.out / "gpr_residual.png",
        dem=grid.z_mean,
        title="GPR residual (obs - GP mean)",
    )


if __name__ == "__main__":
    main()
