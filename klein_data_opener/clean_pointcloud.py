#!/usr/bin/env python3
"""Clean and grid a raw Klein point cloud into a final, usable DEM XYZ.

Takes a raw ENU ``XYZ`` (from ``extract_pointcloud.py``) and produces a
denoised, evenly gridded surface.

Example
-------
    python clean_pointcloud.py out/cloud_full.xyz -o out/cloud_clean.xyz \
        --res 0.25 --preview out/cloud_clean.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "src"))

from klein.denoise import clean  # noqa: E402


def _load_xyz(path: Path) -> np.ndarray:
    try:
        import pandas as pd
        return pd.read_csv(path, sep=r"\s+", header=None, usecols=[0, 1, 2],
                           dtype=np.float64).to_numpy()
    except Exception:
        return np.loadtxt(path, usecols=(0, 1, 2))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path, help="raw ENU XYZ to clean")
    p.add_argument("-o", "--output", type=Path, required=True, help="cleaned XYZ out")
    p.add_argument("--res", type=float, default=0.25, help="grid cell size m (default 0.25)")
    p.add_argument("--min-count", type=int, default=3,
                   help="min points per cell to keep it (default 3)")
    p.add_argument("--max-dev", type=float, default=0.5,
                   help="reject cells > this many m from local median (default 0.5)")
    p.add_argument("--outlier-size", type=int, default=5,
                   help="neighbourhood window (cells) for the local median (default 5)")
    p.add_argument("--outlier-iters", type=int, default=2,
                   help="local-outlier passes (default 2)")
    p.add_argument("--min-island", type=int, default=20,
                   help="drop valid clusters smaller than this many cells (default 20)")
    p.add_argument("--max-hole", type=int, default=8,
                   help="fill NaN gaps up to this many cells (default 8; 0 = none)")
    p.add_argument("--smooth", type=float, default=0.6,
                   help="Gaussian smoothing sigma in cells (default 0.6; 0 = none)")
    p.add_argument("--preview", type=Path, default=None, help="hillshade PNG out")
    args = p.parse_args(argv)

    if not args.input.exists():
        p.error(f"input not found: {args.input}")

    print(f"loading {args.input} ...")
    xyz = _load_xyz(args.input)
    print(f"  {len(xyz):,} points")

    grid, stats = clean(
        xyz, args.res,
        min_count=args.min_count, max_dev=args.max_dev,
        outlier_size=args.outlier_size, outlier_iters=args.outlier_iters,
        min_island=args.min_island, max_hole=args.max_hole,
        smooth_sigma=args.smooth,
    )
    for k, v in stats.items():
        print(f"  {k:>22}: {v:,}")

    out = grid.to_xyz()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(args.output, out, fmt="%.3f")
    print(f"wrote {args.output}  ({len(out):,} cells @ {args.res:g} m)")

    if args.preview:
        from seabed.viz import hillshade
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        hs = hillshade(grid.z)
        fig, ax = plt.subplots(figsize=(11, 8))
        ext = [grid.xmin, grid.xmin + grid.z.shape[1] * grid.resolution,
               grid.ymin, grid.ymin + grid.z.shape[0] * grid.resolution]
        ax.imshow(hs, cmap="gray", origin="lower", extent=ext)
        im = ax.imshow(grid.z, cmap="turbo", origin="lower", extent=ext, alpha=0.55)
        plt.colorbar(im, ax=ax, label="Z (up, m)", fraction=0.04)
        ax.set_title(f"Cleaned seabed DEM ({len(out):,} cells @ {args.res:g} m)")
        ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
        fig.tight_layout(); fig.savefig(args.preview, dpi=150)
        plt.close(fig)
        print(f"wrote {args.preview}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
