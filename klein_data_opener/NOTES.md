# Klein SDF → point cloud — working notes & decisions

Context notes captured while building `klein_data_opener` (companion to
`README.md`, which documents the format and CLIs). This file records *decisions,
findings, and open questions* so the reasoning survives across machines.

## What the data is

- Instrument: **Klein COMET-300**, an **interferometric / bathymetric side-scan**
  sonar on an **AUV** (not a towed fish behind a surface vessel).
- Each `.sdf` interleaves 3 page types per ping: `3501` LF side-scan amplitude,
  `3503` raw bathy staves, **`3511` processed bathymetry** (the XYZ source).
- `3511` gives, per range sample, across-track **Y** and depth **Z** in the
  towfish frame (X/along-track and intensity are empty). Klein's onboard engine
  already applied angle-of-arrival (interferometry) + roll/pitch/heave + sound
  velocity to produce Y/Z.

## Navigation (important)

- **No POS MV / CMR record.** Position comes from **`$PAUV` NMEA-style
  sentences** in the Generic-String (`0x205`) SDFX records, ~10 per ping:
  `time, lat, lon, speed, heading(yaw), pitch, roll, depth, altitude, date`.
- It is the **AUV's own position**, confirmed by: the `$PAUV` label, the empty
  towfish-offset header fields (`fishLat/Lon = 0`), and the platform being
  clearly submerged (depth ~0→20 m; depth + altitude = stable water depth
  ~26–27 m; `$PAUV` altitude ≈ sonar altitude channel).
- Consequence: **no towed-layback error.** Only the small fixed lever-arm
  (nav unit ↔ sonar heads) is unmodeled.

## How the point cloud is built (our part)

1. Parse `3511` → per-point Y (across), Z (depth), quality, SNR.
2. Drop NaN (`-32768`) and low-quality samples.
3. **Heading rotation** of each stripe into ENU + place at the ping's lat/lon
   (`klein/georef.py::to_world`). Along-track dimension = vehicle motion between
   pings. Roll/pitch/heave are NOT re-applied (already in Y/Z from Klein).
4. Stack all pings → cloud. Then robust median grid + local-outlier denoise
   (`klein/denoise.py`).
- Output is **local ENU metres** (origin = first fix); per-point WGS84 lat/lon
  is also available in the pipeline. **No COLMAP / SfM** — direct acoustic
  georeferencing.

## Georeferencing status / distortions (honest)

- Corrected (by Klein): the big per-ping slant-range/flat-bottom layover, via
  true angle + attitude. So each ping's across-track geometry is real.
- **Residual distortions remain** at survey scale: heading/nav error rotates
  stripes; no lever-arm/boresight/patch-test; **no cross-line (bundle)
  adjustment** → lines can disagree (the ribbing); possible refraction/SVP
  residual on outer beams; no tide/vertical-datum reduction.
- **Absolute accuracy = AUV nav** (GPS at surface, INS/DVL underwater; sub-m to
  a few m, may drift). Comparable with other scans, but for a clean overlay:
  reproject to a shared CRS (reference is Gauss-Boaga EPSG:3003/3004), reconcile
  vertical datum/tide, and expect a possible meter-level offset (fix with a tie
  point / ICP).
- The **side-scan imagery (3501 backscatter) is NOT geometrically corrected** —
  still raw slant-range vs ping; needs georectification for image work.

## What we have for the next step (Thomas's ask)

All present in the files:
- **Roll / pitch / yaw**: per-ping roll/pitch/heave vectors + `$PAUV` attitude.
- **Side-scan imagery to georectify**: `3501` `portLf`/`stbdLf` backscatter
  (2500 samples/side/ping).
- **Nav** per ping; **bathy surface** to drape imagery onto (the point cloud).
- Missing for full geo-accuracy: lever-arm/boresight cal, tide/datum, ground
  control.

## Proposed next deliverable

**Georectified side-scan backscatter mosaic** draped on the bathy surface, in
the point cloud's coordinate frame → image for object detection + exact 3D
location per hit. (COLMAP is optical SfM and doesn't fit side-scan; the sonar
equivalent for tightening nav is side-scan mosaicking / micro-navigation /
acoustic SLAM.)

## Reproducing on another machine

Code is in git; the sample `.sdf`, `Logs/`, the Klein spec PDF, and all `out/`
products are **gitignored** (large / proprietary) — copy those separately.
```bash
pip install -e .            # picks up the klein* package (see pyproject.toml)
python klein_data_opener/extract_pointcloud.py FILE.sdf -o out/cloud.xyz --clean 0.5
```
