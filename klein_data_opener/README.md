# klein_data_opener

Open and analyze Klein **SDF/SDFX** (`.sdf`) sonar files and extract a
georeferenced **3D bathymetric point cloud**, ready for the project's
`src/seabed` gridding / anomaly-detection pipeline.

Built from the spec *"15300018 REV 5.8 SDF/SDFX Data Page Definitions"* and
verified against the COMET-300 files in
`250311_scenario1_nice_bathy/250311_Klein_bathy/`.

## Quick start

```bash
# from the repo root, using the project venv
.venv/bin/python klein_data_opener/extract_pointcloud.py \
    klein_data_opener/250311_scenario1_nice_bathy/250311_Klein_bathy/COMET-300_20250311122530_BA0_V14_1.sdf \
    -o out/klein.xyz --preview out/klein.png --las

# quick look (decimate to every 25th ping):
... extract_pointcloud.py FILE.sdf -o out.xyz --ping-stride 25 --preview out.png
```

CLI options: `--ping-stride N`, `--quality-min Q` (0..1, default 0.65),
`--towfish-depth M`, `--max-points N`, `--las`, `--preview PNG`,
`--grid RES` (even DEM XYZ), `--clean RES` (denoised DEM XYZ — see below).

## Cleaning / denoising → a final usable surface

The raw cloud is dense but noisy (multipath/low-SNR fliers, beam-fan stripes,
thin unsupported swath edges, speckle, gaps). `clean_pointcloud.py` turns it
into a regular, denoised DEM — the form of a finished hydrographic grid:

```bash
.venv/bin/python klein_data_opener/clean_pointcloud.py out/cloud_full.xyz \
    -o out/cloud_clean.xyz --res 0.5 --preview out/cloud_clean.png
```

Pipeline (`klein/denoise.py`), all **local** because the seabed spans a wide
depth range (a global Z cut would delete real terrain):

1. **robust median gridding** with a min point count per cell (`--min-count`);
2. **local outlier rejection** — drop cells > `--max-dev` m from their
   neighbourhood median, iterated (`--outlier-iters`);
3. **small-island removal** (`--min-island`);
4. **small-hole fill** of gaps surrounded by data (`--max-hole`; the nadir band
   and between-leg water are left empty — we don't invent seabed);
5. light nan-aware **smoothing** (`--smooth`).

Measured effect on this dataset: local roughness **0.90 m → 0.09 m**, gross
fliers (>0.5 m) **13.4% → 0.1%**. Choose resolution by coverage: **0.5 m gives a
homogeneous, gap-light surface; 0.25 m keeps detail but leaves thin nadir gaps**
in single-pass areas. Same step is available inline as
`extract_pointcloud.py --clean RES`.

### Library use

```python
from klein.pointcloud import build, save_xyz, save_las, save_preview
cloud = build("FILE.sdf", ping_stride=1, quality_min=0.65)
save_xyz(cloud.enu, "out.xyz")        # (N,3) ENU metres -> seabed.io_xyz.load_xyz
print(len(cloud), cloud.bbox(), cloud.origin_latlon)
```

`cloud.enu` is `(N,3)` East/North/Up metres about the first fix — exactly the
shape `seabed.io_xyz.load_xyz` / `seabed.grid.rasterize_xyz` consume. Also
available: `cloud.lat/lon/depth/quality/snr/side`.

## How the format works (what was reverse-engineered)

A `.sdf` file is a stream of **data pages**:

```
[ U32 marker = 0xFFFFFFFF ][ 512-byte header ][ channels... ][ SDFX trailer ]
```

`header.numberBytes` (field 1) counts everything after the marker, so the next
page is at `offset + 4 + numberBytes`. The header is **128 × U32** (version 4);
note field numbers in the spec are 1-based and the ship/fish lat/lon (fields
37–40) are `double`s — see `sdf_format.HEADER_FIELDS`.

These files interleave three page types per ping (`header.pageVersion`):

| pageVersion | meaning | used for the cloud? |
|---|---|---|
| 3501 | LF side-scan (`portLf`, `stbdLf`) | no |
| 3503 | raw bathy pulse-compressed staves | no |
| **3511** | **processed bathy** → XYZ | **yes** |

**3511 channels** are 21 `int16` arrays, each prefixed by an `int16` sample
count (`sdf_format.BATHY_PROCESSED_CHANNELS`). Here only
`Angle, Quality, Y, Z, SNR, Uncertainty` are populated (2500/side); `X`
(along-track) and `Intensity` are empty — each ping is a 2-D across-track fan,
and the along-track axis comes from vehicle motion between pings.

Scaling (defaults; overridden by SDFX Bathy Processed Settings record `0x4`):

| field | raw → value |
|---|---|
| Y, Z | ÷100 → metres |
| Quality | ÷10000 → 0..1 |
| Angle / Roll / Pitch | ÷10000 → radians |
| SNR | ÷100 → dB |

`Y` is +starboard / −port; `Z` is +down, relative to the towfish (≈ `altitude`
near nadir). `-32768` (0x8000) means **NaN** and is dropped.

**Navigation** is embedded but **not** as POS MV. Each page's SDFX trailer holds
ten Generic-String (`0x205`) records carrying `$PAUV` NMEA-style sentences:

```
$PAUV,hhmmss.ssss,A,ddmm.mmmmmm,N,dddmm.mmmmmm,W,speed,heading,pitch,...,DDMMYYYY
```

Decoded lat/lon/heading match the header ship position exactly. We aggregate a
page's fixes to one pose (mean position, circular-mean heading) and rotate the
across-track fan into a local ENU plane anchored at the first fix.

## Modules

| file | role |
|---|---|
| `klein/sdf_format.py` | constants, header layout, channel order, scales |
| `klein/sdf_reader.py` | stream pages, decode header / channels / SDFX records |
| `klein/bathy.py` | 3511 page → towfish-frame fan (Y, Z, quality, snr) |
| `klein/navigation.py` | `$PAUV` parsing → per-ping pose |
| `klein/georef.py` | fan + pose → world ENU metres & lat/lon |
| `klein/pointcloud.py` | accumulate, decimate, export (XYZ/LAS/grid), DEM preview |
| `klein/denoise.py` | clean raw cloud → denoised gridded DEM |
| `extract_pointcloud.py` | command-line front end (extract + grid/clean) |
| `clean_pointcloud.py` | clean an existing XYZ → final DEM |

## Notes / not implemented

- Beam-forming from raw 3503 staves (3511 already gives processed XYZ).
- Side-scan imagery from 3501; lever-arm / sound-velocity recompute (already
  applied by the Klein engine — see `postProcessVersion`).
- The `Logs/LOG_*.gpx` trajectory is available as a fallback nav source if the
  embedded `$PAUV` stream is ever sparse.
- `Z` is relative to the towfish unless `--towfish-depth` is supplied; for
  relative seabed relief (anomaly detection) this is sufficient.
