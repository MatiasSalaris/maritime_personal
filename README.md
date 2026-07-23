# Seabed point-cloud anomaly detection

The main pipeline (`main.py`) rasterizes a seabed point cloud, computes MLS residuals, clusters high-residual cells into discrete objects, renders multi-view images per object, and sends them to an LLM (GPT vision) for object-type labeling.

`baselines/` holds alternate/earlier surface-fitting and segmentation methods (GPR, MLS, PMF, PTD, SAM2) kept for comparison — they only produce residual rasters or masks, not the full cluster→image→LLM pipeline. Shared helpers live under `src/seabed/`; each method has code and a README under `models/<name>/`.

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
python main.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/run
```

Baseline comparisons:

```bash
python baselines/run_pmf.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/pmf
python baselines/run_gpr.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/gpr
python baselines/run_mls.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/mls
python baselines/run_ptd.py resources/3d_scans/your_scan.xyz --resolution 1 --out output/ptd
```

Each method’s options and caveats: **`models/pmf/README_PMF.md`**, **`models/gpr/README_GPR.md`**, **`models/mls/README_MLS.md`**, **`models/ptd/README_PTD.md`**.

Outputs include **`.npy` rasters**, **`extent.json`**, and **PNG** overlays for inspection or downstream LLM crops.
