# GPR (Gaussian Process Regression)

## What it does

We rasterize the cloud to **one Z value per cell** (default **`z_mean`**). A **Gaussian Process** with an **RBF kernel** learns a **smooth mean surface** \(\mu(x,y)\) over cell centres. The **residual** \(z_{\mathrm{obs}} - \mu\) highlights deviations: roughly **positive** where something sticks up (pipe, rock), **negative** where the bed is deeper than the smooth trend (trench), depending on smoothness.

Training uses **at most `--max-train` cells** (default 5000) subsampled when the grid has more valid cells—this keeps the GP cubic solve tractable.

## Inputs / outputs

- **Outputs**: `gpr_residual.npy`, `gpr_residual.png`, `extent.json`.

## Parameters

- **`--resolution`**: grid spacing (m).
- **`--max-train`**: cap on GP training points.
- **`--z-field`**: `z_mean` or `z_min`—mean is stabler in noise; min tracks shallowest echo per cell.

## Strengths

- Single global smooth baseline; good when “normal” seabed is **locally smooth** compared to anomalies.

## Limitations & mitigations

| Problem | Mitigation |
|--------|------------|
| \(O(m^3)\) training cost | Subsample (`--max-train`); keep resolution modest. |
| Oversmoothing thin structures | Finer grid / shorter length-scale (kernel tuning in code); pair with PMF for thin positives. |
| Non-stationarity (sand vs rock) | Tile-wise GPR or shorter RBF length-scale (requires code change). |
| sklearn is CPU-only | For GPU or larger data, replace with **GPyTorch** inducing-point GP later. |

## Run

```bash
python run_gpr.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/gpr
```
