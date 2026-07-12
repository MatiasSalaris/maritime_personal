"""CLI: Progressive TIN densification (PTD-style) → TIN surface + residuals."""

from __future__ import annotations

import argparse
from pathlib import Path

from seabed.grid import rasterize_xyz
from seabed.io_xyz import load_xyz
from seabed.viz import extent_dict, save_raster_npy, save_score_png, save_sidecar_json

from models.ptd.ptd_filter import run_ptd


def main() -> None:
    p = argparse.ArgumentParser(description="Progressive TIN densification (LAStools-style, scipy)")
    p.add_argument("xyz", type=Path, help="ASCII XYZ path")
    p.add_argument("--resolution", type=float, default=1.0, help="Grid cell size (m)")
    p.add_argument("--out", type=Path, default=Path("output/ptd"), help="Output directory")
    p.add_argument("--coarse-seeds", type=float, default=5.0, help="Coarse bin size for initial seeds (m)")
    p.add_argument("--dh-max", type=float, default=0.35, help="Max vertical distance to TIN for ground merge (m)")
    p.add_argument("--max-iter", type=int, default=8, help="Max densification iterations")
    p.add_argument("--max-seeds", type=int, default=25000, help="Max TIN vertices")
    p.add_argument("--max-eval", type=int, default=350000, help="Max points evaluated per iteration")
    p.add_argument("--max-new", type=int, default=8000, help="Max new vertices accepted per iteration")
    p.add_argument("--z-field", choices=("z_min", "z_mean"), default="z_min")
    args = p.parse_args()

    xyz = load_xyz(args.xyz)
    grid = rasterize_xyz(xyz, args.resolution)
    result = run_ptd(
        xyz,
        grid,
        coarse_seed_resolution=args.coarse_seeds,
        dh_max=args.dh_max,
        max_iterations=args.max_iter,
        max_seeds=args.max_seeds,
        max_eval_points=args.max_eval,
        max_new_per_iter=args.max_new,
        z_field=args.z_field,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    xmax = grid.xmin + grid.nx * grid.resolution
    ymax = grid.ymin + grid.ny * grid.resolution
    meta = extent_dict(
        grid.xmin,
        xmax,
        grid.ymin,
        ymax,
        grid.resolution,
        {"method": "ptd", "seed_count_final": result.seed_count_final, "iterations": result.iterations_done},
    )

    save_raster_npy(result.z_tri, args.out / "ptd_z_tri.npy")
    save_raster_npy(result.elevated_residual, args.out / "ptd_elevated_residual.npy")
    save_raster_npy(result.depression_hint, args.out / "ptd_depression_hint.npy")
    save_sidecar_json(args.out / "extent.json", meta)

    save_score_png(
        result.elevated_residual,
        args.out / "ptd_elevated.png",
        dem=grid.z_mean,
        title=f"PTD elevated residual (seeds={result.seed_count_final}, iters={result.iterations_done})",
    )
    save_score_png(
        result.depression_hint,
        args.out / "ptd_depression_hint.png",
        dem=grid.z_mean,
        cmap="viridis",
        title="PTD depression hint (roof − z)",
    )


if __name__ == "__main__":
    main()
