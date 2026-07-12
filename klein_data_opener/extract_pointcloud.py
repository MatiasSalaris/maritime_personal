#!/usr/bin/env python3
"""Extract a georeferenced 3D point cloud from a Klein ``.sdf`` sonar file.

Examples
--------
    python extract_pointcloud.py FILE.sdf -o out.xyz
    python extract_pointcloud.py FILE.sdf -o out.xyz --las --preview out.png \
        --ping-stride 20 --quality-min 0.6
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

# Allow running as a plain script (no install): add this dir and ../src.
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE.parent / "src"))

from klein.pointcloud import (  # noqa: E402
    build, save_grid_xyz, save_las, save_preview, save_xyz,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path, help="input .sdf file")
    p.add_argument("-o", "--output", type=Path, required=True,
                   help="output XYZ path (ENU metres)")
    p.add_argument("--las", action="store_true", help="also write a .las next to the XYZ")
    p.add_argument("--preview", type=Path, default=None,
                   help="write a hillshade DEM preview PNG")
    p.add_argument("--grid", type=float, default=None, metavar="RES",
                   help="also write an evenly-gridded XYZ at RES metres "
                        "(cell-center X Y meanZ), like a DEM export")
    p.add_argument("--clean", type=float, default=None, metavar="RES",
                   help="also write a denoised, gridded DEM XYZ at RES metres "
                        "(robust median grid + outlier/island/hole cleanup)")
    p.add_argument("--ping-stride", type=int, default=1,
                   help="keep every Nth processed ping (default 1)")
    p.add_argument("--quality-min", type=float, default=0.65,
                   help="drop samples below this quality 0..1 (default 0.65)")
    p.add_argument("--towfish-depth", type=float, default=0.0,
                   help="metres to add to Z so depth is below the surface")
    p.add_argument("--max-points", type=int, default=None,
                   help="stop after roughly this many points (quick look)")
    args = p.parse_args(argv)

    if not args.input.exists():
        p.error(f"input not found: {args.input}")

    print(f"reading {args.input} ...")
    cloud = build(
        args.input,
        ping_stride=args.ping_stride,
        quality_min=args.quality_min,
        towfish_depth=args.towfish_depth,
        max_points=args.max_points,
    )

    print("page types:", {f"v{k}": v for k, v in sorted(cloud.page_versions.items())})
    print(f"pings used: {cloud.n_pings}   points: {len(cloud):,}")
    e0, e1, n0, n1 = cloud.bbox()
    print(f"ENU bbox (m): E[{e0:.1f}, {e1:.1f}]  N[{n0:.1f}, {n1:.1f}]")
    print(f"depth (m, +down): {cloud.depth.min():.2f} .. {cloud.depth.max():.2f}")
    print(f"origin lat/lon: {cloud.origin_latlon[0]:.6f}, {cloud.origin_latlon[1]:.6f}")

    save_xyz(cloud.enu, args.output)
    print(f"wrote {args.output}")
    if args.las:
        las_path = args.output.with_suffix(".las")
        save_las(cloud, las_path)
        print(f"wrote {las_path}")
    if args.grid:
        grid_path = args.output.with_name(args.output.stem + f"_grid_{args.grid:g}m.xyz")
        n_cells = save_grid_xyz(cloud, grid_path, args.grid)
        print(f"wrote {grid_path}  ({n_cells:,} cells @ {args.grid:g} m)")
    if args.clean:
        from klein.denoise import clean
        clean_grid, stats = clean(cloud.enu, args.clean)
        clean_path = args.output.with_name(args.output.stem + f"_clean_{args.clean:g}m.xyz")
        np.savetxt(clean_path, clean_grid.to_xyz(), fmt="%.3f")
        print(f"wrote {clean_path}  ({stats['final_cells']:,} cells @ {args.clean:g} m, "
              f"{stats['removed_local_outliers']:,} outliers removed)")
    if args.preview:
        save_preview(cloud, args.preview)
        print(f"wrote {args.preview}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
