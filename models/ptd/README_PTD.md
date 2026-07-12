# PTD (Progressive TIN Densification)

## What it does

This implements a **simplified, scipy-based analogue** of the **progressive TIN densification** idea used in tools such as **LAStools** (`lasground` / related pipelines): start from **sparse ground seeds**, build a **2D Delaunay triangulation** in planimetry (XY), treat **Z on vertices as a piecewise-linear seabed**, and **iteratively add** points that lie close (vertically) to that surface so the TIN **densifies** toward the seabed. The final **TIN height** is evaluated on each raster cell centre; **`elevated_residual = z_obs − z_tri`** highlights objects **above** the fitted surface (e.g. pipe, rock).

This is **not** a byte-for-byte replica of LAStools proprietary settings; it follows the same conceptual loop (seeds → interpolate → accept near-ground → merge vertices).

## Inputs / outputs

- **Inputs**: full point cloud **XYZ** plus the same **`GridRaster`** used elsewhere (`--resolution`).
- **Outputs** (see `run_ptd.py`): `ptd_z_tri.npy`, `ptd_elevated_residual.npy`, optional depression PNG helper, `extent.json`.

## Parameters

| Parameter | Role |
|-----------|------|
| `coarse_seed_resolution` | Size (m) of coarse XY bins for **initial lowest-Z seeds**. Larger → fewer seeds, faster, riskier on rough seabed. |
| `dh_max` | Max vertical gap (m) between point and current TIN for a point to be treated as **ground candidate** and merged. |
| `max_iterations` | Upper bound on densification rounds. |
| `max_seeds` | Cap on TIN vertices (memory / Qhull cost). |
| `max_eval_points` | Subsample of cloud evaluated each iteration. |
| `max_new_per_iter` | Cap on **new** vertices accepted per iteration (after filtering). |
| `z_field` | `z_min` or `z_mean` for residuals vs grid. |

## Strengths

- **Explicit surface** (triangles), intuitive for **bimodal seabed + protruding objects**.
- Good complement to **PMF** (morphology) and **GPR** (smooth global bias).

## Limitations & mitigations

| Problem | Mitigation |
|---------|------------|
| **Convex hull**: `LinearNDInterpolator` is undefined **outside** the XY convex hull of seeds (`nan`). | Widen seeds (`dh_max`, iterations), coarser `coarse_seed_resolution`, or crop AOI inside hull. |
| **Cost** scales with seed count and evaluations | Lower `max_seeds`, `max_eval_points`, fewer iterations. |
| **Steep slopes** | LAStools adds slope tests; here vertical distance only—tune `dh_max`, combine with PMF. |
| **Qhull degeneracy** | Rare collinear seeds get tiny jitter in XY. |

## Run

```bash
python run_ptd.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/ptd
```
