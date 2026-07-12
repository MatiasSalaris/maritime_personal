# Seabed point-cloud anomaly detection

GPR, MLS, PMF, and **PTD** (progressive TIN densification) pipelines for **rasterized** seabed XYZ (`x y z` in metres). Shared helpers live under `src/seabed/`; each method has code and a README under `models/<name>/`.

## Environment (venv)

```bash
cd /path/to/3d_detection
python -m venv .venv
source .venv/bin/activate   # Linux / macOS
pip install -U pip
pip install -e .
```

Alternatively with conda only: create any env with Python ≥ 3.10, then `pip install -e .`.

### Later: PyTorch / GPyTorch (GPU)

Install `torch` from the [official PyTorch instructions](https://pytorch.org/get-started/locally/) for your CUDA version, then `pip install gpytorch`. Not required for the current sklearn GPR baseline.

## Usage

```bash
python run_pmf.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/pmf
python run_gpr.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/gpr
python run_mls.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/mls
python run_ptd.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/ptd
```

Each method’s options and caveats: **`models/pmf/README_PMF.md`**, **`models/gpr/README_GPR.md`**, **`models/mls/README_MLS.md`**, **`models/ptd/README_PTD.md`**.

Outputs include **`.npy` rasters**, **`extent.json`**, and **PNG** overlays for inspection or downstream LLM crops.
