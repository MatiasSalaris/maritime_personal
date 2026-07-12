"""Build, export, and preview a georeferenced point cloud from an ``.sdf`` file.

Streams the file, keeps only processed-bathy (3511) pages, georeferences each
ping with its embedded ``$PAUV`` pose, and accumulates an ENU-metre point cloud
ready for the ``src/seabed`` pipeline.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import sdf_format as fmt
from .bathy import extract_fan
from .georef import Origin, to_world
from .navigation import pose_for_page
from .sdf_reader import iter_pages, iter_sdfx_records, parse_bathy_settings


@dataclass
class Cloud:
    """Accumulated point cloud and its metadata."""

    enu: np.ndarray          # (N, 3) East, North, Up metres about origin
    lat: np.ndarray          # (N,) decimal degrees
    lon: np.ndarray          # (N,)
    depth: np.ndarray        # (N,) metres, +down
    quality: np.ndarray      # (N,)
    snr: np.ndarray          # (N,)
    side: np.ndarray         # (N,) 0=port 1=stbd
    origin_latlon: tuple[float, float]
    page_versions: dict[int, int]
    n_pings: int

    def __len__(self) -> int:
        return self.enu.shape[0]

    def bbox(self) -> tuple[float, float, float, float]:
        e, n = self.enu[:, 0], self.enu[:, 1]
        return float(e.min()), float(e.max()), float(n.min()), float(n.max())


def _read_scales(path: str | Path, max_scan: int = 200) -> fmt.Scales:
    """Find the Bathy Processed Settings record and read its scale factors."""
    scanned = 0
    for page in iter_pages(path):
        if page.version != fmt.PV_BATHY_PROCESSED:
            continue
        for rid, rv, payload in iter_sdfx_records(page):
            if rid == fmt.REC_BATHY_PROCESSED_SETTINGS:
                s = parse_bathy_settings(payload, rv)
                if s is not None:
                    return s
        scanned += 1
        if scanned >= max_scan:
            break
    return fmt.Scales()


def build(
    path: str | Path,
    *,
    ping_stride: int = 1,
    quality_min: float = 0.65,
    towfish_depth: float = 0.0,
    max_points: int | None = None,
) -> Cloud:
    """Extract a georeferenced point cloud.

    ping_stride   : keep every Nth processed ping (decimation).
    quality_min   : drop samples whose quality is below this (0..1).
    towfish_depth : metres added to each Z so depth is below the surface; leave
                    0 to keep depth relative to the towfish.
    max_points    : stop once this many points are accumulated (for quick looks).
    """
    scales = _read_scales(path)
    versions: Counter = Counter()
    origin: Origin | None = None

    cols = {k: [] for k in ("e", "n", "u", "lat", "lon", "depth", "q", "snr", "side")}
    n_pings = 0
    bathy_idx = -1
    total = 0

    for page in iter_pages(path):
        versions[page.version] += 1
        if page.version != fmt.PV_BATHY_PROCESSED:
            continue
        bathy_idx += 1
        if bathy_idx % ping_stride != 0:
            continue

        pose = pose_for_page(page)
        if pose is None:
            continue
        if origin is None:
            origin = Origin.at(pose.lat, pose.lon)

        fan = extract_fan(page, scales, quality_min)
        if len(fan) == 0:
            continue
        w = to_world(fan, pose, origin, towfish_depth=towfish_depth)
        cols["e"].append(w["east"]); cols["n"].append(w["north"]); cols["u"].append(w["up"])
        cols["lat"].append(w["lat"]); cols["lon"].append(w["lon"]); cols["depth"].append(w["depth"])
        cols["q"].append(w["quality"]); cols["snr"].append(w["snr"]); cols["side"].append(w["side"])
        n_pings += 1
        total += len(fan)
        if max_points is not None and total >= max_points:
            break

    if not cols["e"]:
        raise RuntimeError("no processed-bathy points found (check file / quality_min)")

    cat = {k: np.concatenate(v) for k, v in cols.items()}
    enu = np.column_stack([cat["e"], cat["n"], cat["u"]])
    return Cloud(
        enu=enu, lat=cat["lat"], lon=cat["lon"], depth=cat["depth"],
        quality=cat["q"], snr=cat["snr"], side=cat["side"],
        origin_latlon=(origin.lat, origin.lon) if origin else (0.0, 0.0),
        page_versions=dict(versions), n_pings=n_pings,
    )


# --- export ---------------------------------------------------------------
def save_xyz(xyz: np.ndarray, path: str | Path, *, fmt_str: str = "%.3f") -> None:
    """Write an (N, 3) array as space-separated XYZ (loadable by seabed.io_xyz)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savetxt(path, np.asarray(xyz)[:, :3], fmt=fmt_str)


def save_las(cloud: Cloud, path: str | Path) -> None:
    """Write the cloud to a LAS file (ENU metres, with quality as intensity)."""
    import laspy

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = laspy.LasHeader(point_format=3, version="1.2")
    header.offsets = np.min(cloud.enu, axis=0)
    header.scales = np.array([0.001, 0.001, 0.001])
    las = laspy.LasData(header)
    las.x, las.y, las.z = cloud.enu[:, 0], cloud.enu[:, 1], cloud.enu[:, 2]
    inten = np.clip(cloud.quality * 65535, 0, 65535).astype(np.uint16)
    las.intensity = inten
    las.write(path)


def save_grid_xyz(cloud: Cloud, path: str | Path, resolution: float) -> int:
    """Bin the cloud onto a regular grid and write cell-center ``X Y Z`` rows.

    Output matches a gridded-DEM XYZ (one averaged point per cell, evenly
    spaced), like a hydrographic surface export. Z is elevation (up; deeper =
    more negative). Empty cells are skipped. Returns the number of cells written.
    """
    from seabed.grid import rasterize_xyz

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    grid = rasterize_xyz(cloud.enu, resolution)  # enu z = up
    xx, yy = grid.cell_centers_xy()
    ok = grid.count > 0
    out = np.column_stack([xx[ok], yy[ok], grid.z_mean[ok]])
    np.savetxt(path, out, fmt="%.3f")
    return int(ok.sum())


def save_preview(cloud: Cloud, png_path: str | Path, *, resolution: float = 0.25) -> None:
    """Rasterize the cloud to a DEM and render a hillshade PNG via seabed.*."""
    from seabed.grid import rasterize_xyz
    from seabed.viz import hillshade
    import matplotlib.pyplot as plt

    png_path = Path(png_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    # Use depth-as-Z (positive down) so relief reads naturally in the DEM.
    xyz = np.column_stack([cloud.enu[:, 0], cloud.enu[:, 1], cloud.depth])
    grid = rasterize_xyz(xyz, resolution)
    hs = hillshade(grid.z_mean)
    fig, ax = plt.subplots(figsize=(10, 8))
    ax.imshow(hs, cmap="gray", origin="lower",
              extent=[grid.xmin, grid.xmin + grid.nx * grid.resolution,
                      grid.ymin, grid.ymin + grid.ny * grid.resolution])
    ax.set_title(f"Klein bathy DEM hillshade  ({len(cloud):,} pts, {cloud.n_pings} pings)")
    ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
    fig.tight_layout()
    fig.savefig(png_path, dpi=150)
    plt.close(fig)
