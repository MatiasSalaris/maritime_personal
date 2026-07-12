"""Turn a processed-bathy (pageVersion 3511) page into a towfish-frame fan.

Each 3511 ping carries port and starboard arrays of across-track (Y) and depth
(Z) samples in the *towfish* reference frame:

* X (along-track) is ~0 here (the along-track channel is empty in these files);
  the third dimension comes from vehicle motion between pings.
* Y is positive to starboard, negative to port.
* Z is positive downward, relative to the towfish/transducers.

Values are int16 and must be divided by the scale factors. ``-32768`` is NaN.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import sdf_format as fmt
from .sdf_reader import Page, parse_channels


@dataclass
class Fan:
    """One ping's worth of towfish-frame points (port + starboard merged)."""

    x: np.ndarray        # along-track metres (≈0)
    y: np.ndarray        # across-track metres (+stbd, -port)
    z: np.ndarray        # depth metres below towfish (+down)
    quality: np.ndarray  # 0..1
    snr: np.ndarray      # dB
    side: np.ndarray     # int8: 0 = port, 1 = starboard

    def __len__(self) -> int:
        return self.x.size


def _side_points(
    chans: dict[str, np.ndarray], side: str, scales: fmt.Scales, quality_min: float
) -> tuple[np.ndarray, ...]:
    y = chans[f"{side}Y"].astype(np.float64)
    z = chans[f"{side}Z"].astype(np.float64)
    q = chans[f"{side}Quality"].astype(np.float64)
    snr = chans[f"{side}SNR"].astype(np.float64)
    n = min(y.size, z.size)
    if n == 0:
        empty = np.empty(0)
        return empty, empty, empty, empty
    y, z = y[:n], z[:n]
    q = q[:n] if q.size >= n else np.zeros(n)
    snr = snr[:n] if snr.size >= n else np.zeros(n)

    valid = (
        (y != fmt.BATHY_NAN) & (z != fmt.BATHY_NAN) & (q != fmt.BATHY_NAN)
    )
    qf = q / scales.quality
    valid &= qf >= quality_min
    return (
        y[valid] / scales.xyz,
        z[valid] / scales.xyz,
        qf[valid],
        snr[valid] / scales.snr,
    )


def extract_fan(
    page: Page, scales: fmt.Scales | None = None, quality_min: float = 0.65
) -> Fan:
    """Decode a 3511 page into a merged port+starboard towfish-frame fan."""
    if page.version != fmt.PV_BATHY_PROCESSED:
        raise ValueError(f"not a processed-bathy page: pageVersion={page.version}")
    scales = scales or fmt.Scales()
    chans = parse_channels(page.body, fmt.BATHY_PROCESSED_CHANNELS)

    py, pz, pq, psnr = _side_points(chans, "Port", scales, quality_min)
    sy, sz, sq, ssnr = _side_points(chans, "Stbd", scales, quality_min)

    y = np.concatenate([py, sy])
    z = np.concatenate([pz, sz])
    quality = np.concatenate([pq, sq])
    snr = np.concatenate([psnr, ssnr])
    side = np.concatenate([
        np.zeros(py.size, dtype=np.int8),
        np.ones(sy.size, dtype=np.int8),
    ])
    x = np.zeros(y.size, dtype=np.float64)  # along-track ~0
    return Fan(x=x, y=y, z=z, quality=quality, snr=snr, side=side)
