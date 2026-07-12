# PMF (Progressive Morphological Filtering)

## What it does

PMF estimates a **low “ground” envelope** of the seabed using **grey-scale morphological openings** on a raster of **minimum Z per cell** (`z_min`). Cells that sit **above** that envelope get a positive **elevated residual**—useful for pipes, boulders, or debris on the mudline.

Standard PMF targets objects **above** terrain. For **trenches / dredging**, we add a **morphological closing** envelope from above and measure **`closing − z`**, giving positive **depression depth** where the seabed is lower than a smooth local roof.

## Inputs / outputs

- **Input**: ASCII `x y z`, planimetric XY in metres.
- **Outputs** (see `run_pmf.py`): `pmf_elevated_residual.npy`, `pmf_depression_depth.npy`, PNGs, `extent.json` with bounds and resolution.

## Parameters

- **Grid resolution** (`--resolution`): cell size in metres; smaller cells resolve thinner features but cost more memory.
- **`window_sizes_px`** (optional in code): odd footprint sizes for successive openings; larger values follow broader-scale seabed.
- **`--closing`**: footprint size for **grey closing** used for the depression baseline.

## Strengths

- Fast after rasterization (**cost ~ image size**).
- Strong at **elongated or compact positives** (pipeline, rocks) vs a smooth seabed trend.

## Limitations & mitigations

| Problem | Mitigation |
|--------|------------|
| Window vs feature width | Tune footprint sizes; use finer `--resolution`. |
| Sloping seabed biases ground | Literature uses slope-aware PMF variants; here simpler openings—combine with GPR or crop ROI. |
| Rocky roughness looks “elevated” | Heights are small—threshold residuals; fuse with GPR/MLS consensus. |
| Invalid cells | Operations use filled DEM internally; outputs respect valid cells only where `count > 0`. |

## Run

From project root after `pip install -e .`:

```bash
python run_pmf.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/pmf
```
