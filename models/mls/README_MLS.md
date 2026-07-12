# MLS (Moving Least Squares–style local plane residual)

## What it does

Points are **voxel-downsampled** (`--voxel`). For each remaining point, neighbors within **`--radius`** (default **\(2 \times\) voxel**) define a **least-squares plane**; the **orthogonal distance** from the central point to that plane is the local **MLS-type residual**. Residuals are **aggregated per grid cell** (max), producing a raster aligned with the same **`--resolution`** DEM used elsewhere.

This highlights **local geometric inconsistency** (edges of pipes, pits, rough rock) compared to a tangent plane in the neighborhood.

## Inputs / outputs

- **Outputs**: `mls_residual.npy`, `mls_residual.png`, `extent.json`.

## Parameters

- **`--voxel`**: downsampling; larger → fewer points, faster run.
- **`--radius`**: search radius for neighbors (metres); too small → noisy; too large → smearing.
- **`--knn`**: cap on neighbors inside the radius.

## Strengths

- Works directly on **3D geometry**, not only 2.5D min-Z.
- Sensitive to **edges** and **local curvature**.

## Limitations & mitigations

| Problem | Mitigation |
|--------|------------|
| Cost \(O(N \times k)\) | Increase `--voxel`; tune `--radius` / `--knn`. |
| Rough seabed texture stays “high residual” | Interpret together with PMF/GPR; threshold or spatial filtering. |
| Empty cells | Cells with no voxel centre inherit **NaN**—normal for coarse grids. |

## Run

```bash
python run_mls.py resources/3d_scans/your_scan.xyz --resolution 1 --voxel 0.5 --out output/mls
```

## GPU

Open3D may use CUDA for some ops; most cost here is Python/KD-tree queries—**downsampling** matters more than GPU for this baseline.
