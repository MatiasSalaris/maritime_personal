"""Single-script pipeline: point cloud -> MLS 2D -> object detection -> GPT labels -> JSON."""

from __future__ import annotations

import argparse
import base64
import json
import os
from pathlib import Path

import numpy as np

from seabed.grid import rasterize_xyz
from seabed.io_xyz import load_xyz
from seabed.viz import extent_dict, save_raster_npy, save_score_png, save_sidecar_json

from models.mls.mls_residual import run_mls_residual
from models.mls.mls_channels import relief_channel, ridge_channel
from models.mls.mls_extract import (
    ExtentInfo,
    save_clusters_json,
    segment_residual_raster,
)
from models.object_review.object_review import export_review_objects


# Views written by export_review_objects, in the order to tile them.
_VIEW_SUFFIXES = ("top", "front", "side", "3q_ne", "3q_nw", "3q_low")


def load_dotenv(path: Path = Path(".env")) -> None:
    """Populate os.environ from a simple KEY=VALUE .env file (existing vars win)."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_points(path: Path) -> np.ndarray:
    """Load a point cloud into an (N, 3) float array, dispatching on file extension."""
    ext = path.suffix.lower()
    if ext == ".xyz":
        return load_xyz(path)
    if ext in (".ply", ".pcd"):
        import open3d as o3d

        pcd = o3d.io.read_point_cloud(str(path))
        pts = np.asarray(pcd.points, dtype=np.float64)
        if pts.size == 0:
            raise ValueError(f"No points read from {path}")
        return np.ascontiguousarray(pts)
    if ext in (".las", ".laz"):
        import laspy

        las = laspy.read(str(path))
        pts = np.column_stack([las.x, las.y, las.z]).astype(np.float64)
        return np.ascontiguousarray(pts)
    raise ValueError(f"Unsupported point cloud format: {ext}")


def merge_object_views(object_id: int, review_dir: Path) -> Path | None:
    """Tile an object's rendered PNG views into one composite image."""
    from PIL import Image

    prefix = f"object_{object_id:03d}_"
    tiles: list[Image.Image] = []
    for suffix in _VIEW_SUFFIXES:
        p = review_dir / f"{prefix}{suffix}.png"
        if p.is_file():
            tiles.append(Image.open(p).convert("RGB"))
    if not tiles:
        return None

    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    cell_w = max(t.width for t in tiles)
    cell_h = max(t.height for t in tiles)
    canvas = Image.new("RGB", (cols * cell_w, rows * cell_h), (255, 255, 255))
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        x = c * cell_w + (cell_w - tile.width) // 2
        y = r * cell_h + (cell_h - tile.height) // 2
        canvas.paste(tile, (x, y))

    out_path = review_dir / f"{prefix}composite.png"
    canvas.save(out_path)
    return out_path


_ALLOWED_LABELS = ("trench", "pipeline", "rocky region", "Unrecognized")

_SYSTEM_PROMPT = (
    "You are an expert analyst reviewing objects detected in a subsea seabed survey. "
    "Each image shows multiple rendered views (top, front, side, and 3/4 perspectives) of a "
    "single detected region of the seabed point cloud. The object points are highlighted in "
    "orange/red; surrounding seabed context is gray.\n\n"
    "Choose exactly ONE label from this list (use the label string verbatim):\n"
    '- "trench": a regular or irregular depression, groove, or excavation below the surrounding '
    "seabed surface (dug-out channel, cut, or hole in the seabed).\n"
    '- "pipeline": a long, narrow, mostly linear feature that is only slightly visible above or '
    "below the seabed (buried or exposed conduit/cable/pipe).\n"
    '- "rocky region": an area of rocky, bouldery, or uneven hard seabed rather than a single '
    "smooth object.\n"
    '- "Unrecognized": use only when the region does not clearly match trench, pipeline, or '
    "rocky region.\n\n"
    "Respond ONLY with a JSON object containing:\n"
    '- "label": one of the four strings above exactly\n'
    '- "description": one sentence explaining why you chose that label\n'
    '- "confidence": a number between 0 and 1'
)


def label_object_with_gpt(composite_png: Path, record: dict, model: str) -> dict:
    """Send the composite image + geometry stats to OpenAI vision; return label dict."""
    from openai import OpenAI

    client = OpenAI()

    with open(composite_png, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")

    bbox = record["bbox"]
    _source_hint = {
        "roughness": "detected by surface roughness (rough/bouldery or sharp-edged)",
        "relief": "detected as a depression below the surrounding seabed trend",
        "ridge": "detected as a thin linear cut/groove (pipeline- or trench-like)",
    }.get(record.get("source", "roughness"), "")
    stats_text = (
        f"Object geometry (metres): bounding box xmin={bbox['xmin']:.2f}, "
        f"xmax={bbox['xmax']:.2f}, ymin={bbox['ymin']:.2f}, ymax={bbox['ymax']:.2f}. "
        f"Area={record['area_m2']:.2f} m^2, cell_count={record['cell_count']}, "
        f"elongation={record['elongation']:.2f}, max_residual={record['max_residual']:.3f} m. "
        f"Detection channel: {record.get('source', 'roughness')} ({_source_hint})."
    )

    resp = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": stats_text},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{b64}",
                            "detail": "high",
                        },
                    },
                ],
            },
        ],
    )
    content = resp.choices[0].message.content or "{}"
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        parsed = {"label": "Unrecognized", "description": content, "confidence": 0.0}
    label = parsed.get("label", "Unrecognized")
    if label not in _ALLOWED_LABELS:
        label = "Unrecognized"
    return {
        "label": label,
        "description": parsed.get("description", ""),
        "confidence": parsed.get("confidence"),
    }


def main() -> None:
    p = argparse.ArgumentParser(
        description="Point cloud -> MLS raster -> object detection -> GPT labels -> JSON"
    )
    p.add_argument("pointcloud", type=Path, help="Point cloud (.xyz/.ply/.pcd/.las/.laz)")
    p.add_argument("--out", type=Path, default=Path("output/run"), help="Output directory")
    p.add_argument("--resolution", type=float, default=1.0, help="Grid cell size (m)")
    p.add_argument("--voxel", type=float, default=0.5, help="Voxel size for MLS downsampling (m)")
    p.add_argument("--radius", type=float, default=None, help="MLS neighborhood radius (m)")
    p.add_argument("--knn", type=int, default=40, help="Max neighbors in MLS radius")
    p.add_argument(
        "--candidate-percentile",
        type=float,
        default=88.0,
        help="Keep cells at/above this percentile of finite MLS residuals",
    )
    p.add_argument("--residual-floor", type=float, default=0.0, help="Require residual >= this")
    p.add_argument("--absolute-cut", type=float, default=None, help="Override percentile cut level")
    p.add_argument("--min-area-m2", type=float, default=None, help="Drop regions smaller than this")
    p.add_argument(
        "--min-cells",
        type=int,
        default=25,
        help="Drop regions with fewer cells (default: 25; set 0/None to keep all)",
    )
    p.add_argument(
        "--open-px",
        type=int,
        default=1,
        help="Morphological opening radius in cells to remove speckle (default: 1; 0 disables)",
    )
    p.add_argument(
        "--close-px",
        type=int,
        default=1,
        help="Morphological closing radius in cells to bridge small mask gaps (default: 1)",
    )
    p.add_argument("--no-relief", action="store_true", help="Disable the relief (depression) channel")
    p.add_argument("--no-ridge", action="store_true", help="Disable the ridge (linear) channel")
    p.add_argument(
        "--relief-sigma-m", type=float, default=8.0,
        help="Relief trend smoothing scale in metres (larger = broader depressions)",
    )
    p.add_argument(
        "--relief-percentile", type=float, default=96.0,
        help="Keep cells at/above this percentile of relief (depth below trend)",
    )
    p.add_argument("--relief-floor", type=float, default=0.1, help="Require relief >= this (m)")
    p.add_argument(
        "--ridge-sigma-m", type=float, default=3.0,
        help="Ridge/valley detection scale in metres (~ pipeline/trench width)",
    )
    p.add_argument(
        "--ridge-percentile", type=float, default=97.0,
        help="Keep cells at/above this percentile of ridge/valley response",
    )
    p.add_argument("--margin-m", type=float, default=2.0, help="XY crop margin per object")
    p.add_argument("--z-padding-m", type=float, default=1.0, help="Z crop padding per object")
    p.add_argument(
        "--model",
        default="gpt-4.1",
        help="OpenAI vision model (default: gpt-4.1; try gpt-4.1-mini for speed/cost, gpt-5.2 for max quality)",
    )
    p.add_argument("--no-gpt", action="store_true", help="Skip GPT labeling (detection only)")
    p.add_argument("--env-file", type=Path, default=Path(".env"), help="Path to .env with OPENAI_API_KEY")
    args = p.parse_args()

    load_dotenv(args.env_file)

    out = args.out
    out.mkdir(parents=True, exist_ok=True)

    xyz = load_points(args.pointcloud)

    grid = rasterize_xyz(xyz, args.resolution)
    mls = run_mls_residual(
        xyz, grid, voxel_size=args.voxel, search_radius=args.radius, knn=args.knn
    )

    xmax = grid.xmin + grid.nx * grid.resolution
    ymax = grid.ymin + grid.ny * grid.resolution
    meta = extent_dict(grid.xmin, xmax, grid.ymin, ymax, grid.resolution, {"method": "mls"})
    save_raster_npy(mls.score_raster, out / "mls_residual.npy")
    save_sidecar_json(out / "extent.json", meta)
    save_score_png(
        mls.score_raster,
        out / "mls_residual.png",
        dem=grid.z_mean,
        title="MLS local plane residual (max per cell)",
    )

    extent = ExtentInfo(
        xmin=grid.xmin, xmax=xmax, ymin=grid.ymin, ymax=ymax, resolution=grid.resolution
    )

    valid = grid.count > 0
    relief = ridge = None
    if not args.no_relief:
        relief = relief_channel(grid.z_mean, valid, args.relief_sigma_m / grid.resolution)
        save_raster_npy(relief, out / "relief.npy")
        save_score_png(
            np.where(relief > 0, relief, np.nan), out / "relief.png",
            dem=grid.z_mean, title="Relief (depth below smoothed trend)",
        )
    if not args.no_ridge:
        ridge = ridge_channel(grid.z_mean, valid, args.ridge_sigma_m / grid.resolution)
        save_raster_npy(ridge, out / "ridge.npy")
        save_score_png(
            ridge, out / "ridge.png",
            dem=grid.z_mean, title="Ridge/valley response (linear features)",
        )

    labels, records = segment_residual_raster(
        mls.score_raster,
        extent,
        candidate_percentile=args.candidate_percentile,
        residual_floor=args.residual_floor,
        absolute_cut=args.absolute_cut,
        open_px=max(0, args.open_px),
        close_px=max(0, args.close_px),
        min_area_m2=args.min_area_m2,
        min_cells=args.min_cells,
        relief=relief,
        ridge=ridge,
        relief_percentile=args.relief_percentile,
        relief_floor=args.relief_floor,
        ridge_percentile=args.ridge_percentile,
    )
    save_raster_npy(labels, out / "labels.npy")
    save_clusters_json(out / "clusters.json", records)

    review_dir = out / "objects"
    export_review_objects(
        xyz,
        labels,
        extent,
        review_dir,
        ids=None,
        margin_m=args.margin_m,
        z_padding_m=args.z_padding_m,
        max_render_points=80_000,
        save_png=True,
    )

    api_key_present = bool(os.environ.get("OPENAI_API_KEY"))
    do_gpt = not args.no_gpt and api_key_present
    if not args.no_gpt and not api_key_present:
        print("OPENAI_API_KEY not set; skipping GPT labeling (detection outputs still written).")

    zones = []
    for rec in records:
        xmin_b, xmax_b, ymin_b, ymax_b = rec.bbox
        composite = merge_object_views(rec.id, review_dir)
        zone = {
            "id": rec.id,
            "label": None,
            "description": None,
            "confidence": None,
            "source": rec.source,
            "bbox": {"xmin": xmin_b, "xmax": xmax_b, "ymin": ymin_b, "ymax": ymax_b},
            "area_m2": rec.area_m2,
            "cell_count": rec.cell_count,
            "elongation": rec.elongation,
            "max_residual": rec.max_residual,
            "image": str(composite) if composite is not None else None,
        }

        if do_gpt and composite is not None:
            zone.update(label_object_with_gpt(composite, zone, args.model))

        zones.append(zone)

    results = {
        "source": {
            "pointcloud": str(args.pointcloud),
            "resolution": args.resolution,
            "model": args.model if do_gpt else None,
            "labeled": do_gpt,
        },
        "zones": zones,
    }
    with open(out / "results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"Detected {len(zones)} zone(s). Results written to {out / 'results.json'}")


if __name__ == "__main__":
    main()
